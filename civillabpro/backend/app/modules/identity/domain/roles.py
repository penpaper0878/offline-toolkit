"""Custom roles (IDN-011): the rules of an organisation's own roles, without the framework.

A role is a set of permissions (``resource:action``). Five system roles are fixed in code (``identity.permissions``); an
organisation adds its own as named sets of the same permissions. Three rules hold for every role:

* **What a permission needs comes with it.** Changing a design needs reading it, and reading a design needs opening its project:
  a role is kept *closed* under each permission's ``implies``, so it never holds a permission it cannot use.
* **The owner's permission is the owner's.** ``org:manage`` (the organisation's settings, its letterhead and its rules) is held by
  the owner role alone, so a custom role cannot hold it and an owner is never made by a custom role.
* **No one grants what they do not hold.** A person gives a role to someone, or defines or changes a role, only if every
  permission of that role is one of their own; and changes someone's account only if that person may do nothing they may not.
  This is the owner rule ("only an owner makes an owner") stated for every role.

Permissions are plain strings here; ``identity.permissions.P`` names the same set, which a test holds equal.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Permission:
    code: str
    label: str
    group: str
    description: str
    implies: tuple[str, ...] = ()


OWNER_ONLY = "org:manage"

# In the order the roles screen shows them, by group.
CATALOGUE: dict[str, Permission] = {p.code: p for p in (
    Permission("org:manage", "Manage the organisation", "Organisation",
               "The organisation's name, letterhead, logo and rules (such as two-factor sign-in for everyone). The owner's alone."),
    Permission("user:manage", "Manage users and roles", "Organisation",
               "Invite people, give them roles, deactivate them, send password links, reset two-factor sign-in, define roles; "
               "never beyond the permissions one holds."),
    Permission("audit:read", "Read the audit trail", "Organisation", "Who did what, and when, across the organisation."),
    Permission("project:read", "Open projects", "Projects", "See the projects (those open to the organisation, and those one is a "
               "member of), their files and their document register."),
    Permission("project:write", "Create and edit projects", "Projects", "New projects, their details and status.", ("project:read",)),
    Permission("project:delete", "Delete projects", "Projects", "A project and everything in it.", ("project:read",)),
    Permission("project:access", "Open every project and choose members", "Projects",
               "Restrict a project to its members and choose them; who holds this opens every project.", ("project:read",)),
    Permission("design:read", "Read designs", "Designs", "Designs, their calculations, drawings, schedules and revisions.",
               ("project:read",)),
    Permission("design:write", "Design", "Designs", "New designs and revisions of them.", ("design:read",)),
    Permission("design:delete", "Delete designs", "Designs", "A design and its revisions.", ("design:read",)),
    Permission("design:approve", "Approve designs", "Designs", "Approve a design another engineer made (or one's own, where the "
               "organisation allows it).", ("design:read",)),
    Permission("estimate:read", "Read estimates", "Estimates", "Estimates, measurement books, bills, schedules of rates and rate "
               "analyses.", ("project:read",)),
    Permission("estimate:write", "Prepare estimates", "Estimates", "Estimates and their revisions, entries in the measurement book, "
               "draft bills.", ("estimate:read",)),
    Permission("estimate:issue", "Issue estimates and pass bills", "Estimates", "Issue an estimate, check measurement book entries, "
               "pass a bill.", ("estimate:read",)),
    Permission("rates:manage", "Manage schedules of rates", "Estimates", "Import schedules of rates; prepare and reprice the "
               "organisation's rate analyses.", ("estimate:read",)),
    Permission("standards:read", "Read the standards library", "Standards", "The register of standards, the clauses the engines "
               "cite, the entries and notes."),
    Permission("standards:manage", "Manage the standards library", "Standards", "The register of standards, their status and "
               "amendments, and the clause entries.", ("standards:read",)),
    Permission("standards:note", "Write notes on clauses", "Standards", "Notes on clauses, signed by their author.", ("standards:read",)),
    Permission("file:write", "Manage project files", "Files and documents", "Add, rename and delete a project's files.",
               ("project:read",)),
    Permission("document:write", "Register documents", "Files and documents", "Documents and their revisions in the register; "
               "draft transmittals.", ("project:read",)),
    Permission("document:issue", "Issue transmittals", "Files and documents", "Issue a transmittal and record its receipt.",
               ("project:read",)),
)}

GRANTABLE = frozenset(CATALOGUE) - {OWNER_ONLY}
MAX_NAME = 80
MAX_DESCRIPTION = 300


def closure(permissions: Iterable[str]) -> frozenset[str]:
    """The permissions with everything they need (each one's ``implies``), repeatedly; unknown codes dropped."""
    out: set[str] = set()
    todo = [p for p in permissions if p in CATALOGUE]
    while todo:
        p = todo.pop()
        if p not in out:
            out.add(p)
            todo.extend(CATALOGUE[p].implies)
    return frozenset(out)


def ordered(permissions: Iterable[str]) -> list[str]:
    """In the catalogue's order, as the roles screen lists them."""
    held = set(permissions)
    return [code for code in CATALOGUE if code in held]


def clean_name(raw: str) -> str:
    return " ".join(raw.split())


def role_problems(name: str, permissions: Iterable[str], taken: Iterable[str]) -> list[str]:
    """Why a custom role may not be saved as given, or none. ``taken`` are the names in use: the system roles' labels and codes and
    the organisation's other roles."""
    out: list[str] = []
    name = clean_name(name)
    perms = list(permissions)
    if len(name) < 2 or len(name) > MAX_NAME:
        out.append(f"Give the role a name of 2 to {MAX_NAME} characters.")
    elif name.casefold() in {t.casefold() for t in taken}:
        out.append(f"There is a role called {name} already: choose another name.")
    unknown = sorted(p for p in perms if p not in CATALOGUE)
    if unknown:
        out.append(f"Unknown permissions: {', '.join(unknown)}.")
    if OWNER_ONLY in perms:
        out.append(f"{CATALOGUE[OWNER_ONLY].label} ({OWNER_ONLY}) is the owner's alone: a custom role cannot hold it.")
    if not closure(p for p in perms if p in GRANTABLE):
        out.append("Choose at least one permission.")
    return out


def beyond(actor: Iterable[str], wanted: Iterable[str]) -> list[str]:
    """The permissions of ``wanted`` that ``actor`` does not hold, in the catalogue's order: none when the actor may grant it."""
    mine = set(actor)
    return ordered(p for p in wanted if p not in mine)


def labels(permissions: Iterable[str]) -> str:
    return ", ".join(CATALOGUE[p].label.lower() for p in ordered(permissions))
