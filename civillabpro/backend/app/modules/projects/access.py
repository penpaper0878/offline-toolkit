"""Who may open a project (IDN-010, D48).

An open project is the organisation's: everyone in it reaches it with their role. A restricted project is reached only by
its members and by those who manage access (owners and administrators, ``project:access``), who see every project. To
anyone else a restricted project, and everything in it, is not found, as another organisation's records are.

Every service that reads a project's records goes through ``can_open`` (one record) or ``visible`` (a query).
"""

from __future__ import annotations

import uuid

from sqlalchemy import ColumnElement, Select, or_, select, true
from sqlalchemy.orm import Session

from app.modules.identity.models import AuditLog, User
from app.modules.identity.permissions import P, has_permission
from app.modules.projects.models import Project, ProjectMember


def manages_access(user: User) -> bool:
    return has_permission(user.role, P.PROJECT_ACCESS)


def hidden_projects(user: User) -> Select[tuple[uuid.UUID]] | None:
    """The ids of the organisation's projects this user may not open, or None when they may open every one."""
    if manages_access(user):
        return None
    mine = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    return select(Project.id).where(Project.org_id == user.org_id, Project.restricted.is_(True), Project.id.not_in(mine))


def visible(user: User, project_id: ColumnElement[uuid.UUID]) -> ColumnElement[bool]:
    """A condition for a query: the row's project (``project_id``, never null) is one this user may open."""
    hidden = hidden_projects(user)
    return true() if hidden is None else project_id.not_in(hidden)


def audit_visible(user: User) -> ColumnElement[bool]:
    """A condition on the audit log: an entry of no project, or of a project this user may open. An entry of a deleted project is
    shown (its project is no longer restricted to anyone)."""
    hidden = hidden_projects(user)
    return true() if hidden is None else or_(AuditLog.project_id.is_(None), AuditLog.project_id.not_in(hidden))


def can_open(db: Session, user: User, project: Project) -> bool:
    if project.org_id != user.org_id:
        return False
    if not project.restricted or manages_access(user):
        return True
    return db.get(ProjectMember, (project.id, user.id)) is not None


def can_open_id(db: Session, user: User, project_id: uuid.UUID) -> bool:
    project = db.get(Project, project_id)
    return project is not None and can_open(db, user, project)
