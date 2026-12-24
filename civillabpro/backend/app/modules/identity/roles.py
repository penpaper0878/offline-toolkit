"""An organisation's own roles (IDN-011), and the rule that no one grants what they do not hold.

The rules are in ``domain/roles.py``; this applies them to the organisation's records. Every role of another organisation is
"Role not found.", as any other record is.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.modules.identity.audit import audit
from app.modules.identity.domain import roles as rules
from app.modules.identity.models import CustomRole, SsoConfig, User
from app.modules.identity.permissions import (
    CUSTOM,
    ROLE_DESCRIPTIONS,
    ROLE_LABELS,
    ROLE_PERMISSIONS,
    P,
    Role,
    custom_permissions,
    permissions_of_user,
)


def _codes(perms: frozenset[P]) -> set[str]:
    return {p.value for p in perms}


def _mine(actor: User) -> set[str]:
    return _codes(permissions_of_user(actor))


# ----------------------------------------------------------------------------------------------------------------- listing


def _holders(db: Session, org_id: uuid.UUID) -> tuple[dict[str, int], dict[uuid.UUID, int]]:
    by_role = dict(db.execute(select(User.role, func.count()).where(User.org_id == org_id).group_by(User.role)).all())
    by_custom = dict(db.execute(select(User.custom_role_id, func.count()).where(User.org_id == org_id, User.custom_role_id.is_not(None))
                                .group_by(User.custom_role_id)).all())
    return by_role, by_custom


def _org_roles(db: Session, org_id: uuid.UUID) -> list[CustomRole]:
    return sorted(db.scalars(select(CustomRole).where(CustomRole.org_id == org_id)), key=lambda r: r.name.casefold())


def list_roles(db: Session, viewer: User) -> list[dict[str, Any]]:
    """The system roles, then the organisation's own by name: what each may do, how many people hold it, and whether the viewer
    may give it (they manage users and hold every permission it has)."""
    mine = _mine(viewer)
    manages = P.USER_MANAGE.value in mine
    by_role, by_custom = _holders(db, viewer.org_id)
    out: list[dict[str, Any]] = []
    for role, perms in ROLE_PERMISSIONS.items():
        codes = _codes(perms)
        out.append({"role": role.value, "id": None, "label": ROLE_LABELS[role], "description": ROLE_DESCRIPTIONS[role],
                    "permissions": rules.ordered(codes), "system": True, "holders": by_role.get(role.value, 0),
                    "assignable": manages and not rules.beyond(mine, codes), "editable": False})
    for r in _org_roles(db, viewer.org_id):
        codes = _codes(custom_permissions(r.permissions))
        ok = manages and not rules.beyond(mine, codes)
        out.append({"role": str(r.id), "id": r.id, "label": r.name, "description": r.description, "permissions": rules.ordered(codes),
                    "system": False, "holders": by_custom.get(r.id, 0), "assignable": ok, "editable": ok and viewer.custom_role_id != r.id})
    return out


def permission_catalogue() -> list[dict[str, Any]]:
    return [{"code": p.code, "label": p.label, "group": p.group, "description": p.description, "implies": list(p.implies),
             "grantable": p.code in rules.GRANTABLE} for p in rules.CATALOGUE.values()]


def get_role(db: Session, viewer: User, role_id: uuid.UUID) -> CustomRole:
    r = db.get(CustomRole, role_id)
    if r is None or r.org_id != viewer.org_id:
        raise NotFound("Role not found.")
    return r


# ----------------------------------------------------------------------------------------------------------------- defining


def _taken(db: Session, org_id: uuid.UUID, other_than: uuid.UUID | None = None) -> list[str]:
    names = [*ROLE_LABELS.values(), *(r.value for r in Role), CUSTOM]
    return names + [r.name for r in _org_roles(db, org_id) if r.id != other_than]


def _checked(db: Session, actor: User, name: str, permissions: list[str], other_than: uuid.UUID | None = None) -> tuple[str, list[str]]:
    problems = rules.role_problems(name, permissions, _taken(db, actor.org_id, other_than))
    if problems:
        raise Invalid(" ".join(problems))
    codes = rules.closure(permissions)
    over = rules.beyond(_mine(actor), codes)
    if over:
        raise Forbidden(f"Your own role does not allow {rules.labels(over)}: a role you define holds only permissions you hold.")
    return rules.clean_name(name), rules.ordered(codes)


def create_role(db: Session, actor: User, name: str, description: str, permissions: list[str]) -> CustomRole:
    clean, codes = _checked(db, actor, name, permissions)
    r = CustomRole(org_id=actor.org_id, name=clean, description=" ".join(description.split())[: rules.MAX_DESCRIPTION], permissions=codes)
    db.add(r)
    db.flush()
    audit(db, actor, "role.created", "role", r.id, f"Role {r.name} created", {"permissions": codes})
    return r


def _not_own(actor: User, r: CustomRole, what: str) -> None:
    """No one changes their own permissions: the role one holds is changed or deleted by someone else who manages users."""
    if actor.custom_role_id == r.id:
        raise Conflict(f"You hold {r.name} yourself: someone else who manages users {what} it, so no one changes their own permissions.")


def update_role(db: Session, actor: User, role_id: uuid.UUID, changes: dict[str, Any]) -> CustomRole:
    r = get_role(db, actor, role_id)
    _not_own(actor, r, "changes")
    was = _codes(custom_permissions(r.permissions))
    over = rules.beyond(_mine(actor), was)
    if over:
        raise Forbidden(f"{r.name} allows {rules.labels(over)}, which your own role does not: only someone who holds all of it may change it.")
    old_name = r.name
    clean, codes = _checked(db, actor, changes.get("name", r.name), changes.get("permissions", r.permissions), other_than=r.id)
    r.name, r.permissions = clean, codes
    if "description" in changes:
        r.description = " ".join(changes["description"].split())[: rules.MAX_DESCRIPTION]
    db.flush()
    detail: dict[str, Any] = {"added": rules.ordered(set(codes) - was), "removed": rules.ordered(was - set(codes))}
    if clean != old_name:
        detail["renamed"] = f"{old_name} to {clean}"
    said = [f"renamed from {old_name}"] if clean != old_name else []
    said += [f"now may {rules.labels(detail['added'])}"] if detail["added"] else []
    said += [f"no longer may {rules.labels(detail['removed'])}"] if detail["removed"] else []
    audit(db, actor, "role.updated", "role", r.id, f"Role {r.name} updated" + (": " + "; ".join(said) if said else ""), detail)
    return r


def delete_role(db: Session, actor: User, role_id: uuid.UUID) -> None:
    r = get_role(db, actor, role_id)
    _not_own(actor, r, "deletes")
    over = rules.beyond(_mine(actor), _codes(custom_permissions(r.permissions)))
    if over:
        raise Forbidden(f"{r.name} allows {rules.labels(over)}, which your own role does not: only someone who holds all of it may delete it.")
    if db.scalar(select(SsoConfig.id).where(SsoConfig.org_id == actor.org_id, SsoConfig.default_role == str(r.id))):
        raise Conflict(f"Single sign-on gives {r.name} to the people it makes accounts for: choose another role there first (Organisation).")
    held = db.scalar(select(func.count()).select_from(User).where(User.custom_role_id == r.id)) or 0
    if held:
        raise Conflict(f"{held} {'person holds' if held == 1 else 'people hold'} {r.name} (inactive accounts included): give them another role first.")
    audit(db, actor, "role.deleted", "role", r.id, f"Role {r.name} deleted")
    db.delete(r)


# ----------------------------------------------------------------------------------------------------------------- giving


class Assignment:
    """A role as it will be stored on a user: the system code (or "custom" with the role) and what it allows."""

    def __init__(self, role: str, custom: CustomRole | None, permissions: set[str], label: str) -> None:
        self.role, self.custom, self.permissions, self.label = role, custom, permissions, label

    def apply(self, user: User) -> None:
        user.role = self.role
        user.custom_role_id = self.custom.id if self.custom is not None else None
        user.custom_role = self.custom


def assignment_for(db: Session, org_id: uuid.UUID, key: str) -> Assignment:
    """The role named by ``key`` in the organisation: a system role's code, or the id of one of its own roles ("Role not found."
    for another organisation's). Who may give it is the caller's to decide."""
    try:
        system = Role(key)
    except ValueError:
        system = None
    if system is not None:
        return Assignment(system.value, None, _codes(ROLE_PERMISSIONS[system]), ROLE_LABELS[system])
    try:
        role_id = uuid.UUID(key)
    except ValueError:
        raise Invalid(f"Choose a role: {', '.join(r.value for r in Role)}, or one of the organisation's own.") from None
    r = db.get(CustomRole, role_id)
    if r is None or r.org_id != org_id:
        raise NotFound("Role not found.")
    return Assignment(CUSTOM, r, _codes(custom_permissions(r.permissions)), r.name)


def resolve(db: Session, actor: User, key: str) -> Assignment:
    """The role named by ``key`` (a system role's code, or the id of one of the organisation's roles), if the actor may give it."""
    assignment = assignment_for(db, actor.org_id, key)
    if assignment.role == Role.OWNER.value and actor.role != Role.OWNER.value:
        raise Forbidden("Only an owner can make someone an owner.")
    over = rules.beyond(_mine(actor), assignment.permissions)
    if over:
        raise Forbidden(f"{assignment.label} allows {rules.labels(over)}, which your own role does not: you can give only a role "
                        "whose permissions you hold.")
    return assignment


def check_may_manage(actor: User, user: User, what: str) -> None:
    """The actor may change ``user``'s account only if ``user`` may do nothing the actor may not (an owner's, only an owner)."""
    if user.role == Role.OWNER.value and actor.role != Role.OWNER.value:
        raise Forbidden(f"Only an owner can {what} of an owner.")
    over = rules.beyond(_mine(actor), _codes(permissions_of_user(user)))
    if over:
        raise Forbidden(f"{user.full_name} may {rules.labels(over)}, which your own role does not allow: only someone who may do as much "
                        f"can {what}.")
