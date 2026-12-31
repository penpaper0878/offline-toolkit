"""Per-project membership (IDN-010, D48). A restricted project is opened only by its members and by the owners and administrators;
to anyone else it, and everything in it, is not found, exactly as another organisation's records are. An open project is the
organisation's, as before."""

import re
import uuid
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.main import app
from app.modules.identity.models import AuditLog
from tests.conftest import PASSWORD, login

DOC = {"items": [{"id": "a", "description": "Cement concrete M20 in footings", "unit": "cum", "rate": 6544.15, "quantity_mode": "direct",
                  "quantity": 10.0}]}
SCOPED = {"project_id", "design_id", "estimate_id", "entry_id", "bill_id", "file_id", "document_id", "revision_id", "transmittal_id"}
BODY = {"post", "put", "patch"}


def _access(client, headers, project_id, restricted, members=()):
    return client.put(f"/api/v1/projects/{project_id}/access", headers=headers, json={"restricted": restricted, "members": [str(m) for m in members]})


def _changes() -> dict[str, str]:
    """What the last change of access recorded (the audit API shows the summary; the detail is kept for the record)."""
    with Session(get_engine()) as s:
        return s.scalars(select(AuditLog.detail).where(AuditLog.action == "project.access_changed").order_by(AuditLog.created_at.desc())).first()


def _ids(client, owner) -> dict[str, str]:
    return {u["email"].split("@")[0]: u["id"] for u in client.get("/api/v1/users", headers=owner).json()}


@pytest.fixture()
def closed(client, team, project):
    """The project with a design, an issued estimate, a checked measurement and a draft bill, then restricted to the engineer. The
    reviewer and the viewer, and a second engineer ("outsider"), are not members."""
    pid = project["id"]
    r = client.post("/api/v1/users", headers=team["owner"], json={"full_name": "Outside Engineer", "email": "outsider@sahyadri.example",
                                                                  "role": "engineer", "password": PASSWORD})
    assert r.status_code == 201, r.text
    team["outsider"] = login(client, "outsider@sahyadri.example")
    d = client.post(f"/api/v1/projects/{pid}/designs", headers=team["engineer"], json={"element_type": "beam", "name": "B1", "inputs": {}}).json()
    net = client.post(f"/api/v1/projects/{pid}/designs", headers=team["engineer"],
                      json={"element_type": "distribution_network", "name": "Zone 1", "inputs": {}}).json()
    est = client.post(f"/api/v1/projects/{pid}/estimates", headers=team["engineer"], json={"title": "Foundations"}).json()
    assert client.put(f"/api/v1/estimates/{est['id']}", headers=team["engineer"], json={"title": "Foundations", "doc": DOC}).status_code == 200
    assert client.post(f"/api/v1/estimates/{est['id']}/issue", headers=team["reviewer"]).status_code == 200
    m = client.post(f"/api/v1/estimates/{est['id']}/measurement-book", headers=team["engineer"],
                    json={"item_id": "a", "measured_on": date.today().isoformat(), "location": "Footings",
                          "lines": [{"description": "F1", "nos": 1, "length": 1.8, "breadth": 1.8, "depth": 0.45}]})
    assert m.status_code == 201, m.text
    assert client.post(f"/api/v1/mb-entries/{m.json()['id']}/check", headers=team["reviewer"]).status_code == 200
    b = client.post(f"/api/v1/estimates/{est['id']}/bills", headers=team["engineer"],
                    json={"kind": "running", "upto": date.today().isoformat(), "premium_pct": 0.0, "deductions": [], "notes": ""})
    assert b.status_code == 201, b.text
    f = client.post(f"/api/v1/projects/{pid}/files", headers=team["engineer"], params={"name": "Soil report.pdf"}, content=b"%PDF-1.7 bore logs")
    assert f.status_code == 201, f.text
    doc = client.post(f"/api/v1/projects/{pid}/documents", headers=team["engineer"],
                      json={"title": "Soil report", "kind": "report", "revision": {"status": "for_information", "file_id": f.json()["id"]}})
    assert doc.status_code == 201, doc.text
    t = client.post(f"/api/v1/projects/{pid}/transmittals", headers=team["engineer"],
                    json={"to_organisation": "Municipal Corporation", "purpose": "for_information", "items": [{"document_id": doc.json()["id"]}]})
    assert t.status_code == 201, t.text
    users = _ids(client, team["owner"])
    r = _access(client, team["admin"], pid, True, [users["engineer"]])
    assert r.status_code == 200, r.text
    return {"project_id": pid, "design_id": d["id"], "estimate_id": est["id"], "entry_id": m.json()["id"], "bill_id": b.json()["id"], "rev": "0",
            "file_id": f.json()["id"], "document_id": doc.json()["id"], "revision_id": doc.json()["current"]["id"], "transmittal_id": t.json()["id"],
            "network_id": net["id"], "fmt": "epanet", "users": users}


def _scoped_routes():
    for path, ops in app.openapi()["paths"].items():
        names = set(re.findall(r"{(\w+)}", path))
        if names & SCOPED:
            for method in ops:
                yield method, path, names


def _call(client, headers, method, path, names, values):
    if "fmt" in names:  # a design written as a file: the network, which writes EPANET files (a beam writes none)
        values = {**values, "design_id": values["network_id"]}
    url = path.format(**{n: values[n] for n in names})
    return client.request(method.upper(), url, headers=headers, json={} if method in BODY else None)


def test_every_route_of_a_restricted_project_answers_a_non_member_as_for_a_record_that_does_not_exist(client, team, closed):
    nowhere = {**{k: str(uuid.uuid4()) for k in SCOPED}, "rev": "0", "fmt": "epanet", "network_id": str(uuid.uuid4())}
    routes = list(_scoped_routes())
    assert len(routes) >= 60  # the walk reaches every project-scoped route, not a chosen few
    for method, path, names in routes:
        for who in ("outsider", "reviewer", "viewer"):
            real = _call(client, team[who], method, path, names, closed)
            ghost = _call(client, team[who], method, path, names, nowhere)
            assert real.status_code == ghost.status_code and real.status_code >= 400, (who, method, path, real.status_code, ghost.status_code)
            if real.status_code == 404:
                assert real.json() == ghost.json(), (who, method, path)
    # the member, on every read, gets what an owner gets
    for method, path, names in routes:
        if method == "get":
            member = _call(client, team["engineer"], method, path, names, closed)
            owner = _call(client, team["owner"], method, path, names, closed)
            assert member.status_code == owner.status_code, (method, path, member.status_code, owner.status_code)
            assert member.status_code != 404 or "{rev}" in path, (method, path)
    # nothing the non-members tried changed anything
    assert client.get(f"/api/v1/designs/{closed['design_id']}", headers=team["owner"]).json()["revision"] == 0
    assert client.get(f"/api/v1/bills/{closed['bill_id']}", headers=team["owner"]).json()["status"] == "draft"
    assert client.get(f"/api/v1/transmittals/{closed['transmittal_id']}", headers=team["owner"]).json()["status"] == "draft"
    assert client.get(f"/api/v1/documents/{closed['document_id']}", headers=team["owner"]).status_code == 200


def test_lists_counts_search_and_the_audit_leave_the_project_out(client, team, closed):
    pid = closed["project_id"]
    for who in ("outsider", "reviewer", "viewer"):
        h = team[who]
        assert client.get("/api/v1/projects", headers=h).json() == {"items": [], "total": 0}
        assert client.get("/api/v1/estimates", headers=h).json() == []
        assert client.get("/api/v1/search", headers=h, params={"q": "ward"}).json() == []
        assert client.get("/api/v1/search", headers=h, params={"q": "B1"}).json() == []
        s = client.get("/api/v1/dashboard/summary", headers=h).json()
        assert (s["projects"]["total"], s["designs"]["total"], s["recent_designs"]) == (0, 0, [])
        assert all(a["entity_id"] not in (pid, closed["design_id"], closed["network_id"], closed["estimate_id"]) for a in s["activity"])
        assert sum(day["count"] for day in s["design_activity"]) == 0
    log = client.get("/api/v1/users/audit", headers=team["reviewer"]).json()
    assert {"user.created", "organization.created"} <= {e["action"] for e in log}
    assert not any(e["action"].startswith(("project.", "design.", "estimate.", "mb.", "bill.", "file.")) for e in log), [e["action"] for e in log]
    # the member and the managers see it all
    for who in ("engineer", "owner", "admin"):
        h = team[who]
        assert client.get("/api/v1/projects", headers=h).json()["total"] == 1
        assert [x["kind"] for x in client.get("/api/v1/search", headers=h, params={"q": "B1"}).json()] == ["design"]
        assert client.get("/api/v1/dashboard/summary", headers=h).json()["designs"]["total"] == 2  # the beam and the network
    assert client.get("/api/v1/projects", headers=team["owner"]).json()["items"][0]["restricted"] is True
    audit = client.get("/api/v1/users/audit", headers=team["admin"]).json()
    assert audit[0]["action"] == "project.access_changed" and audit[0]["summary"] == "Access to SC-2026-014: members only, 1 members"
    assert _changes() == {"restricted": "False -> True", "added": "Engineer User"}


def test_a_clause_lists_only_the_designs_the_reader_may_open(client, team, closed):
    assert client.post("/api/v1/standards/load-built-in", headers=team["owner"]).status_code == 200
    is456 = next(s["id"] for s in client.get("/api/v1/standards", headers=team["owner"]).json() if s["key"] == "IS 456:2000")
    url = f"/api/v1/standards/{is456}/clause"
    assert [d["name"] for d in client.get(url, headers=team["engineer"], params={"key": "Cl. 26.5.1.1"}).json()["designs"]] == ["B1"]
    c = client.get(url, headers=team["viewer"], params={"key": "Cl. 26.5.1.1"}).json()
    assert (c["designs"], c["designs_total"]) == ([], 0)


def test_a_member_works_in_the_project_with_their_role(client, team, closed):
    pid = closed["project_id"]
    eng = team["engineer"]
    assert client.patch(f"/api/v1/projects/{pid}", headers=eng, json={"name": "Ward 12 Community Hall, phase 2"}).status_code == 200
    r = client.post(f"/api/v1/projects/{pid}/designs", headers=eng, json={"element_type": "slab", "name": "S1", "inputs": {}})
    assert r.status_code == 201, r.text
    # the role still governs: a member who is a viewer reads, and may not write
    users = closed["users"]
    assert _access(client, team["owner"], pid, True, [users["engineer"], users["viewer"]]).status_code == 200
    assert client.get(f"/api/v1/projects/{pid}", headers=team["viewer"]).status_code == 200
    assert client.post(f"/api/v1/projects/{pid}/designs", headers=team["viewer"], json={"element_type": "slab", "name": "S2", "inputs": {}}).status_code == 403
    # a member may read who has access, and may not change it
    a = client.get(f"/api/v1/projects/{pid}/access", headers=eng).json()
    assert a["restricted"] is True and a["can_manage"] is False
    assert [m["full_name"] for m in a["members"]] == ["Engineer User", "Viewer User"]
    assert [m["role"] for m in a["managers"]] == ["admin", "owner"]
    assert _access(client, eng, pid, False).status_code == 403


def test_only_owners_and_administrators_change_access_and_members_must_be_of_the_organisation(client, team, project):
    pid = project["id"]
    users = _ids(client, team["owner"])
    for who in ("engineer", "reviewer", "viewer"):
        assert _access(client, team[who], pid, True, [users["engineer"]]).status_code == 403
    stranger = client.post("/api/v1/auth/register", json={"organization_name": "Other Org", "full_name": "Other Owner", "email": "o@other.example",
                                                          "password": PASSWORD}).json()
    other = {"Authorization": f"Bearer {stranger['access_token']}"}
    them = client.get("/api/v1/users", headers=other).json()[0]["id"]
    r = _access(client, team["owner"], pid, True, [users["engineer"], them])
    assert r.status_code == 422 and r.json()["error"]["message"] == "A member is not a user of this organisation."
    assert _access(client, team["owner"], pid, True, [str(uuid.uuid4())]).status_code == 422
    assert client.get(f"/api/v1/projects/{pid}", headers=team["engineer"]).json()["restricted"] is False  # nothing changed
    assert _access(client, other, pid, True).status_code == 404  # another organisation's project
    # restricted with no members: only the managers open it
    a = _access(client, team["owner"], pid, True).json()
    assert (a["restricted"], a["members"], a["can_manage"]) == (True, [], True)
    assert client.get(f"/api/v1/projects/{pid}", headers=team["engineer"]).status_code == 404
    assert client.get(f"/api/v1/projects/{pid}", headers=team["admin"]).status_code == 200
    # an unchanged setting records nothing
    before = len(client.get("/api/v1/users/audit", headers=team["owner"], params={"limit": 200}).json())
    assert _access(client, team["owner"], pid, True).status_code == 200
    assert len(client.get("/api/v1/users/audit", headers=team["owner"], params={"limit": 200}).json()) == before


def test_opening_the_project_again_restores_access_and_keeps_the_members(client, team, closed):
    pid = closed["project_id"]
    users = closed["users"]
    assert client.get(f"/api/v1/projects/{pid}/export", headers=team["viewer"]).status_code == 404
    a = _access(client, team["owner"], pid, False, [users["engineer"]]).json()
    assert a["restricted"] is False and [m["full_name"] for m in a["members"]] == ["Engineer User"]
    for who in ("outsider", "reviewer", "viewer"):
        assert client.get(f"/api/v1/designs/{closed['design_id']}", headers=team[who]).status_code == 200
    assert client.get(f"/api/v1/projects/{pid}/export", headers=team["viewer"]).status_code == 200
    log = client.get("/api/v1/users/audit", headers=team["reviewer"]).json()
    assert [e["action"] for e in log[:2]] == ["project.exported", "project.access_changed"] and _changes() == {"restricted": "True -> False"}
    # restricting it again restores the same members
    a = _access(client, team["owner"], pid, True, [m["user_id"] for m in a["members"]]).json()
    assert [m["full_name"] for m in a["members"]] == ["Engineer User"]
    # a removed member is named in the audit and loses the project
    assert _access(client, team["owner"], pid, True).status_code == 200
    assert _changes() == {"removed": "Engineer User"}
    assert client.get(f"/api/v1/projects/{pid}", headers=team["engineer"]).status_code == 404


def test_a_restricted_project_travels_open_and_a_deleted_member_leaves_the_list(client, team, closed):
    pid = closed["project_id"]
    archive = client.get(f"/api/v1/projects/{pid}/export", headers=team["engineer"]).json()
    assert "restricted" not in archive["project"]
    archive["project"]["code"] = "SC-2026-015"
    r = client.post("/api/v1/projects/import", headers=team["engineer"], json=archive)
    assert r.status_code == 201, r.text
    copy = r.json()["project"]["id"]
    assert client.get(f"/api/v1/projects/{copy}", headers=team["viewer"]).json()["restricted"] is False  # an import arrives open
    # the member list follows the organisation's users: a member made inactive stays listed, marked so
    users = closed["users"]
    assert client.patch(f"/api/v1/users/{users['engineer']}", headers=team["owner"], json={"is_active": False}).status_code == 200
    a = client.get(f"/api/v1/projects/{pid}/access", headers=team["owner"]).json()
    assert [(m["full_name"], m["is_active"]) for m in a["members"]] == [("Engineer User", False)]
