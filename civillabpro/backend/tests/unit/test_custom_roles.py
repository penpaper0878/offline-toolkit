"""Custom roles (IDN-011): the catalogue, what each permission needs, the checks on a role, and what a user may do."""

from types import SimpleNamespace

import pytest

from app.modules.identity.domain import roles as rules
from app.modules.identity.permissions import CUSTOM, ROLE_PERMISSIONS, P, permissions_of_user, role_key, role_label

TAKEN = ["Owner", "Administrator", "owner", "admin", "custom", "Site engineer"]


def test_the_catalogue_names_every_permission_and_the_system_roles_are_closed():
    assert set(rules.CATALOGUE) == {p.value for p in P}
    for perms in ROLE_PERMISSIONS.values():
        codes = {p.value for p in perms}
        assert rules.closure(codes) == codes
    assert rules.GRANTABLE == {p.value for p in P} - {"org:manage"}
    for p in rules.CATALOGUE.values():  # what a permission needs is itself a permission, and grantable
        assert set(p.implies) <= rules.GRANTABLE


def test_a_permission_brings_what_it_needs():
    assert rules.closure(["design:write"]) == {"design:write", "design:read", "project:read"}
    assert rules.closure(["rates:manage"]) == {"rates:manage", "estimate:read", "project:read"}
    assert rules.closure(["standards:note", "audit:read"]) == {"standards:note", "standards:read", "audit:read"}
    assert rules.closure(["nonsense", "file:write"]) == {"file:write", "project:read"}
    assert rules.closure([]) == frozenset()
    assert rules.ordered(["design:read", "project:read", "audit:read"]) == ["audit:read", "project:read", "design:read"]


@pytest.mark.parametrize(("name", "perms", "problem"), [
    ("Draughtsman", ["design:write"], None),
    ("  Draughtsman  ", ["design:write"], None),
    ("D", ["design:write"], "a name of 2 to 80"),
    ("x" * 81, ["design:write"], "a name of 2 to 80"),
    ("site ENGINEER", ["design:write"], "There is a role called site ENGINEER already"),
    ("ADMINISTRATOR", ["design:read"], "already"),
    ("Owner", ["design:read"], "already"),
    ("Custom", ["design:read"], "already"),
    ("Site lead", ["design:write", "teleport:now"], "Unknown permissions: teleport:now."),
    ("Site lead", ["org:manage", "design:read"], "the owner's alone"),
    ("Site lead", [], "at least one permission"),
    ("Site lead", ["org:manage"], "at least one permission"),
])
def test_a_role_is_checked(name, perms, problem):
    found = rules.role_problems(name, perms, TAKEN)
    if problem is None:
        assert found == []
    else:
        assert any(problem in p for p in found), found


def test_no_one_grants_what_they_do_not_hold():
    engineer = {p.value for p in ROLE_PERMISSIONS["engineer"]}
    assert rules.beyond(engineer, rules.closure(["design:write"])) == []
    assert rules.beyond(engineer, ["design:approve", "design:read", "audit:read"]) == ["audit:read", "design:approve"]
    assert rules.labels(["design:approve", "audit:read"]) == "read the audit trail, approve designs"


def _user(role, perms=None, name="Draughtsman", role_id="3f2b1c3e-0000-4000-8000-000000000001"):
    custom = SimpleNamespace(permissions=perms, name=name) if perms is not None else None
    return SimpleNamespace(role=role, custom_role=custom, custom_role_id=role_id if role == CUSTOM else None)


def test_what_a_user_may_do_is_resolved_from_their_role():
    assert permissions_of_user(_user("reviewer")) == ROLE_PERMISSIONS["reviewer"]
    held = permissions_of_user(_user(CUSTOM, ["design:write"]))
    assert {p.value for p in held} == {"design:write", "design:read", "project:read"}
    # the owner's permission stored on a custom role (by an edit of the database) still gives nothing of the owner's
    assert P.ORG_MANAGE not in permissions_of_user(_user(CUSTOM, ["org:manage", "user:manage"]))
    assert permissions_of_user(SimpleNamespace(role=CUSTOM, custom_role=None, custom_role_id=None)) == frozenset()
    assert permissions_of_user(_user("superuser")) == frozenset()
    assert (role_key(_user("engineer")), role_label(_user("engineer"))) == ("engineer", "Design engineer")
    u = _user(CUSTOM, ["design:read"])
    assert (role_key(u), role_label(u)) == ("3f2b1c3e-0000-4000-8000-000000000001", "Draughtsman")
