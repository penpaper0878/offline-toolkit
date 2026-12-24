"""Role-based access control.

Permissions are ``resource:action`` strings. System roles map to fixed
permission sets; endpoints ask for a permission, never for a role, so an
organisation's own roles (IDN-011, ``domain/roles.py``) need no endpoint
changes. A user holds a system role, or ``custom`` with the organisation's
role they were given; what they may do is resolved on every request.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from app.modules.identity.domain import roles as rules


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    ENGINEER = "engineer"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


class P(StrEnum):
    ORG_MANAGE = "org:manage"
    USER_MANAGE = "user:manage"
    AUDIT_READ = "audit:read"
    PROJECT_READ = "project:read"
    PROJECT_WRITE = "project:write"
    PROJECT_DELETE = "project:delete"
    PROJECT_ACCESS = "project:access"  # restrict a project to its members and choose them; who holds it sees every project
    DESIGN_READ = "design:read"
    DESIGN_WRITE = "design:write"
    DESIGN_DELETE = "design:delete"
    DESIGN_APPROVE = "design:approve"
    ESTIMATE_READ = "estimate:read"
    ESTIMATE_WRITE = "estimate:write"
    ESTIMATE_ISSUE = "estimate:issue"
    RATES_MANAGE = "rates:manage"  # schedules of rates and the organisation's rate analyses
    STANDARDS_READ = "standards:read"
    STANDARDS_MANAGE = "standards:manage"  # the register of standards and the clause entries
    STANDARDS_NOTE = "standards:note"  # notes on clauses, signed by their author
    FILE_WRITE = "file:write"  # add, rename and delete a project's files (PLAT-012); reading them goes with the project
    DOCUMENT_WRITE = "document:write"  # the document register: documents, their revisions, draft transmittals (PLAT-013)
    DOCUMENT_ISSUE = "document:issue"  # issue a transmittal and record its receipt; reading the register goes with the project


_READ = {P.PROJECT_READ, P.DESIGN_READ, P.ESTIMATE_READ, P.STANDARDS_READ}

ROLE_PERMISSIONS: dict[Role, frozenset[P]] = {
    Role.OWNER: frozenset(P),
    Role.ADMIN: frozenset(set(P) - {P.ORG_MANAGE}),
    Role.ENGINEER: frozenset(_READ | {P.PROJECT_WRITE, P.DESIGN_WRITE, P.DESIGN_DELETE, P.ESTIMATE_WRITE, P.RATES_MANAGE, P.STANDARDS_MANAGE,
                                      P.STANDARDS_NOTE, P.FILE_WRITE, P.DOCUMENT_WRITE, P.DOCUMENT_ISSUE}),
    Role.REVIEWER: frozenset(_READ | {P.DESIGN_APPROVE, P.ESTIMATE_ISSUE, P.AUDIT_READ, P.STANDARDS_NOTE, P.DOCUMENT_ISSUE}),
    Role.VIEWER: frozenset(_READ),
}

ROLE_LABELS = {
    Role.OWNER: "Owner",
    Role.ADMIN: "Administrator",
    Role.ENGINEER: "Design engineer",
    Role.REVIEWER: "Reviewer / checker",
    Role.VIEWER: "Viewer",
}


ROLE_DESCRIPTIONS = {
    Role.OWNER: "Everything, the organisation's settings, letterhead and rules included; the only role that makes an owner.",
    Role.ADMIN: "Everything but the organisation's settings: users and roles, every project, the audit trail.",
    Role.ENGINEER: "Designs, estimates, schedules of rates, the standards library, project files and the document register.",
    Role.REVIEWER: "Reads everything; approves designs, issues estimates and passes bills, issues transmittals, reads the audit trail.",
    Role.VIEWER: "Reads projects, designs, estimates and the standards library.",
}

# ``users.role`` of a user who holds one of the organisation's own roles (``users.custom_role_id``).
CUSTOM = "custom"


def permissions_of(role: str) -> frozenset[P]:
    """A system role's permissions; none for anything else."""
    try:
        return ROLE_PERMISSIONS[Role(role)]
    except ValueError:
        return frozenset()


def custom_permissions(stored: list[str] | None) -> frozenset[P]:
    """A custom role's permissions as stored, closed and without the owner's (``domain/roles.py``)."""
    return frozenset(P(p) for p in rules.closure(stored or []) if p in rules.GRANTABLE)


def permissions_of_user(user: Any) -> frozenset[P]:
    """What a user may do: their system role's permissions, or their custom role's. A custom role that has gone gives nothing."""
    if user.role == CUSTOM:
        role = user.custom_role
        return custom_permissions(role.permissions) if role is not None else frozenset()
    return permissions_of(user.role)


def can(user: Any, permission: P) -> bool:
    return permission in permissions_of_user(user)


def role_key(user: Any) -> str:
    """How a user's role is named to the client: a system role's code, or the id of the organisation's role."""
    return str(user.custom_role_id) if user.role == CUSTOM else user.role


def role_label(user: Any) -> str:
    if user.role == CUSTOM:
        return user.custom_role.name if user.custom_role is not None else "No role"
    try:
        return ROLE_LABELS[Role(user.role)]
    except ValueError:
        return user.role
