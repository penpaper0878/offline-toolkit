"""Custom roles (IDN-011): an organisation's own roles, given to users, resolved on every request, and never beyond the giver's."""

from tests.conftest import PASSWORD, login, register

API = "/api/v1"


def _role(client, headers, name="Draughtsman", permissions=("design:write",), description="Drawings and bar schedules"):
    return client.post(f"{API}/users/roles", headers=headers, json={"name": name, "description": description, "permissions": list(permissions)})


def _add(client, headers, email, role, name="Dev Patel"):
    return client.post(f"{API}/users", headers=headers, json={"full_name": name, "email": email, "role": role, "password": PASSWORD})


def test_a_role_is_defined_given_and_resolved(client, team, project):
    owner = team["owner"]
    r = _role(client, owner)
    assert r.status_code == 201, r.text
    role = r.json()
    # what a permission needs comes with it, in the catalogue's order
    assert role["permissions"] == ["project:read", "design:read", "design:write"]
    assert (role["label"], role["system"], role["holders"], role["assignable"], role["editable"]) == ("Draughtsman", False, 0, True, True)
    assert role["role"] == role["id"]

    u = _add(client, owner, "dev@sahyadri.example", role["role"])
    assert u.status_code == 201, u.text
    assert (u.json()["role"], u.json()["role_label"]) == (role["id"], "Draughtsman")
    dev = login(client, "dev@sahyadri.example")
    me = client.get(f"{API}/auth/me", headers=dev).json()
    assert me["permissions"] == ["design:read", "design:write", "project:read"]
    assert me["role_label"] == "Draughtsman"

    # the permissions decide, not the role's name: a project opens, a design may be saved, an estimate may not be read
    assert client.get(f"{API}/projects/{project['id']}", headers=dev).status_code == 200
    assert client.get(f"{API}/estimates", headers=dev).status_code == 403
    assert client.post(f"{API}/projects", headers=dev, json={"code": "X-1", "name": "X", "client": "", "state": "Gujarat",
                                                             "project_type": "building"}).status_code == 403

    # a change to the role applies at once to everyone who holds it
    r = client.patch(f"{API}/users/roles/{role['id']}", headers=owner, json={"permissions": ["design:write", "estimate:read"]})
    assert r.status_code == 200, r.text
    assert client.get(f"{API}/estimates", headers=dev).status_code == 200
    listed = {x["label"]: x for x in client.get(f"{API}/users/roles", headers=owner).json()}
    assert listed["Draughtsman"]["holders"] == 1
    assert [x["label"] for x in client.get(f"{API}/users/roles", headers=owner).json()][:5] == [
        "Owner", "Administrator", "Design engineer", "Reviewer / checker", "Viewer"]
    assert listed["Design engineer"]["holders"] == 1 and listed["Owner"]["holders"] == 1

    # a role someone holds is not deleted; given another role, it may be
    r = client.delete(f"{API}/users/roles/{role['id']}", headers=owner)
    assert r.status_code == 409 and "1 person holds Draughtsman" in r.json()["error"]["message"]
    dev_id = u.json()["id"]
    r = client.patch(f"{API}/users/{dev_id}", headers=owner, json={"role": "viewer"})
    assert r.status_code == 200 and (r.json()["role"], r.json()["role_label"]) == ("viewer", "Viewer")
    assert client.get(f"{API}/auth/me", headers=dev).json()["permissions"] == ["design:read", "estimate:read", "project:read", "standards:read"]
    assert client.delete(f"{API}/users/roles/{role['id']}", headers=owner).status_code == 204
    assert client.get(f"{API}/users/roles", headers=owner).json()[-1]["label"] == "Viewer"

    log = client.get(f"{API}/users/audit", headers=owner).json()
    actions = [e["action"] for e in log]
    for a in ("role.created", "role.updated", "role.deleted"):
        assert a in actions
    assert any(e["summary"] == "Role Draughtsman updated: now may read estimates" for e in log)
    assert any(e["summary"] == "User Dev Patel added as Draughtsman" for e in log)
    assert any(e["summary"] == "User Dev Patel updated: role Draughtsman to Viewer" for e in log)


def test_a_role_is_checked(client, team):
    owner = team["owner"]
    assert _role(client, owner).status_code == 201
    for name, perms, status, text in [
        ("draughtsman", ["design:read"], 422, "There is a role called draughtsman already"),
        ("Design Engineer", ["design:read"], 422, "already"),
        ("Site lead", ["org:manage", "design:read"], 422, "the owner's alone"),
        ("Site lead", ["design:fly"], 422, "Unknown permissions: design:fly."),
        ("Site lead", [], 422, "at least one permission"),
    ]:
        r = _role(client, owner, name, perms)
        assert r.status_code == status and text in r.json()["error"]["message"], (name, r.text)
    # roles and permissions are open to read for everyone signed in; changing them is managing users
    assert client.get(f"{API}/users/roles", headers=team["viewer"]).status_code == 200
    cat = client.get(f"{API}/users/permissions", headers=team["viewer"]).json()
    assert len(cat) == 21 and cat[0]["code"] == "org:manage" and cat[0]["grantable"] is False
    assert next(p for p in cat if p["code"] == "design:approve")["implies"] == ["design:read"]
    assert _role(client, team["engineer"], "Site lead", ["design:read"]).status_code == 403
    assert all(not r["assignable"] for r in client.get(f"{API}/users/roles", headers=team["engineer"]).json())


def test_no_one_grants_what_they_do_not_hold(client, team):
    owner, admin = team["owner"], team["admin"]
    # someone who manages users but cannot approve designs
    coord = _role(client, owner, "Coordinator", ["user:manage", "project:write", "document:write"]).json()
    assert _add(client, owner, "coord@sahyadri.example", coord["id"], "Coord Inator").status_code == 201
    co = login(client, "coord@sahyadri.example")
    roles = {r["label"]: r for r in client.get(f"{API}/users/roles", headers=co).json()}
    assert roles["Viewer"]["assignable"] is False  # a viewer reads designs and estimates, which the coordinator does not
    assert roles["Coordinator"]["assignable"] is True and roles["Coordinator"]["editable"] is False
    # no one changes their own permissions: the coordinator's role is someone else's to change
    r = client.patch(f"{API}/users/roles/{coord['id']}", headers=co, json={"permissions": ["user:manage"]})
    assert r.status_code == 409 and "You hold Coordinator yourself" in r.json()["error"]["message"]
    assert client.delete(f"{API}/users/roles/{coord['id']}", headers=co).status_code == 409

    r = _add(client, co, "x@sahyadri.example", "reviewer")
    assert r.status_code == 403 and "Reviewer / checker allows" in r.json()["error"]["message"] and "approve designs" in r.json()["error"]["message"]
    r = _role(client, co, "Approver", ["design:approve"])
    assert r.status_code == 403 and "a role you define holds only permissions you hold" in r.json()["error"]["message"]
    filer = _role(client, co, "Filer", ["document:write"]).json()
    assert filer["editable"] is True
    assert client.patch(f"{API}/users/roles/{filer['id']}", headers=co, json={"name": "Document filer"}).json()["label"] == "Document filer"
    r = client.post(f"{API}/users/invitations", headers=co, json={"full_name": "Ina", "email": "ina@sahyadri.example", "role": "engineer"})
    assert r.status_code == 403
    # an engineer may do what the coordinator may not: their account is not the coordinator's to change
    eng_id = next(u["id"] for u in client.get(f"{API}/users", headers=owner).json() if u["role"] == "engineer")
    r = client.patch(f"{API}/users/{eng_id}", headers=co, json={"is_active": False})
    assert r.status_code == 403 and "which your own role does not allow" in r.json()["error"]["message"]
    assert client.post(f"{API}/users/{eng_id}/password-link", headers=co).status_code == 403
    assert client.post(f"{API}/users/{eng_id}/two-factor/reset", headers=co).status_code == 403
    # a role with more than one's own is not one's to change or delete
    wide = _role(client, owner, "Lead", ["design:approve", "user:manage"]).json()
    assert client.patch(f"{API}/users/roles/{wide['id']}", headers=co, json={"name": "Lead engineer"}).status_code == 403
    assert client.delete(f"{API}/users/roles/{wide['id']}", headers=co).status_code == 403

    # an administrator may give any role but the owner's, and change any account but an owner's
    assert _add(client, admin, "lead@sahyadri.example", wide["id"], "Lea Lead").status_code == 201
    assert _add(client, admin, "o2@sahyadri.example", "owner").status_code == 403
    owner_id = next(u["id"] for u in client.get(f"{API}/users", headers=owner).json() if u["role"] == "owner")
    r = client.patch(f"{API}/users/{owner_id}", headers=admin, json={"designation": "Partner"})
    assert r.status_code == 403 and "Only an owner can change the account of an owner." == r.json()["error"]["message"]
    # and the last owner stays an owner
    r = client.patch(f"{API}/users/{owner_id}", headers=owner, json={"role": coord["id"]})
    assert r.status_code == 409


def test_another_organisations_roles_are_not_found(client, team):
    mine = _role(client, team["owner"]).json()
    other = register(client, "owner@narmada.example", "Narmada Associates", "Nirav Owner")
    assert _add(client, other, "dev@narmada.example", mine["id"]).status_code == 404
    assert client.patch(f"{API}/users/roles/{mine['id']}", headers=other, json={"name": "Mine now"}).status_code == 404
    assert client.delete(f"{API}/users/roles/{mine['id']}", headers=other).status_code == 404
    assert [r["label"] for r in client.get(f"{API}/users/roles", headers=other).json()][-1] == "Viewer"
    # the same name in another organisation is that organisation's own
    assert _role(client, other).status_code == 201
    assert _add(client, other, "dev@narmada.example", "superuser").status_code == 422


def test_a_custom_role_may_open_every_project_and_choose_members(client, team, project):
    owner = team["owner"]
    pid = project["id"]
    pm = _role(client, owner, "Project manager", ["project:access", "project:write"]).json()
    assert _add(client, owner, "pm@sahyadri.example", pm["id"], "Pia Manager").status_code == 201
    h = login(client, "pm@sahyadri.example")
    r = client.put(f"{API}/projects/{pid}/access", headers=owner, json={"restricted": True, "members": []})
    assert r.status_code == 200, r.text
    assert client.get(f"{API}/projects", headers=team["engineer"]).json()["total"] == 0
    assert client.get(f"{API}/projects", headers=h).json()["total"] == 1  # who may choose members opens every project
    a = client.get(f"{API}/projects/{pid}/access", headers=h).json()
    assert a["can_manage"] is True
    assert {(m["full_name"], m["role_label"]) for m in a["managers"]} >= {("Pia Manager", "Project manager"), ("Asha Owner", "Owner")}
