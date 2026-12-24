from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Invalid, NotFound
from app.modules.identity.models import User
from app.modules.identity.service import audit
from app.modules.projects import access
from app.modules.projects.models import Project, ProjectMember
from app.modules.projects.schemas import MemberOut, ProjectAccessIn, ProjectCreate, ProjectUpdate


def get_project(db: Session, viewer: User, project_id: uuid.UUID) -> Project:
    """Fetch a project the user may open. Another tenant's project, and a restricted one they are not a member of, read as not found."""
    project = db.get(Project, project_id)
    if project is None or not access.can_open(db, viewer, project):
        raise NotFound("Project not found.")
    return project


def list_projects(db: Session, viewer: User, q: str = "", status: str | None = None, limit: int = 50, offset: int = 0) -> tuple[list[Project], int]:
    stmt = select(Project).where(Project.org_id == viewer.org_id, access.visible(viewer, Project.id))
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(Project.name).like(like), func.lower(Project.code).like(like), func.lower(Project.client).like(like)))
    if status:
        stmt = stmt.where(Project.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Project.updated_at.desc()).limit(limit).offset(offset))
    return list(rows), total


def create_project(db: Session, actor: User, data: ProjectCreate) -> Project:
    code = data.code.strip()
    if db.scalar(select(Project.id).where(Project.org_id == actor.org_id, func.lower(Project.code) == code.lower())):
        raise Conflict(f"Job number {code} is already in use.")
    project = Project(org_id=actor.org_id, created_by=actor.id, **{**data.model_dump(), "code": code})
    db.add(project)
    db.flush()
    audit(db, actor, "project.created", "project", project.id, f"Project {project.code} {project.name} created", project_id=project.id)
    return project


REQUIRED = {"code": "job number", "name": "project name", "project_type": "type", "status": "status"}
CLEARABLE = ("client", "location", "state", "description")


def update_project(db: Session, actor: User, project_id: uuid.UUID, data: ProjectUpdate) -> Project:
    """Change the fields sent. The audit records each field that changed, as it was and as it is."""
    project = get_project(db, actor, project_id)
    changes = data.model_dump(exclude_unset=True)
    for key, label in REQUIRED.items():
        if key in changes and changes[key] is None:
            raise Invalid(f"The {label} cannot be removed; leave it out to keep it.")
    for key in CLEARABLE:
        if key in changes and changes[key] is None:
            changes[key] = ""
    if "code" in changes:
        changes["code"] = changes["code"].strip()
        if db.scalar(select(Project.id).where(Project.org_id == actor.org_id, func.lower(Project.code) == changes["code"].lower(), Project.id != project.id)):
            raise Conflict(f"Job number {changes['code']} is already in use.")
    start, end = changes.get("start_date", project.start_date), changes.get("end_date", project.end_date)
    if start and end and end < start:
        raise Invalid("The end date is before the start date.")
    was = {k: getattr(project, k) for k in changes}
    changed = {k: v for k, v in changes.items() if v != was[k]}
    if not changed:
        return project
    old_code = project.code
    for key, value in changed.items():
        setattr(project, key, value)
    summary = f"Project {project.code} updated" + (f" (job number was {old_code})" if "code" in changed else "")
    audit(db, actor, "project.updated", "project", project.id, summary,
          {k: f"{'' if was[k] is None else was[k]} -> {'' if v is None else v}"[:200] for k, v in changed.items()}, project_id=project.id)
    return project


def delete_project(db: Session, actor: User, project_id: uuid.UUID) -> None:
    project = get_project(db, actor, project_id)
    audit(db, actor, "project.deleted", "project", project.id, f"Project {project.code} {project.name} deleted", project_id=project.id)
    db.delete(project)


def _member(u: User) -> MemberOut:
    return MemberOut(user_id=u.id, full_name=u.full_name, designation=u.designation, role=u.role_key, role_label=u.role_label, is_active=u.is_active)


def project_access(db: Session, viewer: User, project_id: uuid.UUID) -> dict[str, Any]:
    """Who may open the project: its members (while it is restricted, only they), and the owners and administrators, who open every project."""
    project = get_project(db, viewer, project_id)
    members = db.scalars(select(User).join(ProjectMember, ProjectMember.user_id == User.id).where(ProjectMember.project_id == project.id)
                         .order_by(User.full_name))
    everyone = db.scalars(select(User).where(User.org_id == viewer.org_id, User.is_active.is_(True)).order_by(User.full_name))
    return {"restricted": project.restricted, "members": [_member(u) for u in members],
            "managers": [_member(u) for u in everyone if access.manages_access(u)], "can_manage": access.manages_access(viewer)}


def set_access(db: Session, actor: User, project_id: uuid.UUID, data: ProjectAccessIn) -> dict[str, Any]:
    """Open the project to the organisation or restrict it to the members given, replacing the list. The audit names who was added and removed."""
    project = get_project(db, actor, project_id)
    wanted = list(dict.fromkeys(data.members))
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(wanted), User.org_id == actor.org_id))} if wanted else {}
    if len(users) != len(wanted):
        raise Invalid("A member is not a user of this organisation.", [{"field": "members", "message": "not a user of this organisation"}])
    current = {m.user_id: m for m in db.scalars(select(ProjectMember).where(ProjectMember.project_id == project.id))}
    added = [users[u] for u in wanted if u not in current]
    removed = [u for u in current if u not in users]
    was = project.restricted
    if removed:
        db.execute(delete(ProjectMember).where(ProjectMember.project_id == project.id, ProjectMember.user_id.in_(removed)))
    for u in added:
        db.add(ProjectMember(project_id=project.id, user_id=u.id, added_by=actor.id))
    project.restricted = data.restricted
    if added or removed or was != data.restricted:
        gone = [u.full_name for u in db.scalars(select(User).where(User.id.in_(removed)))] if removed else []
        state = "members only" if data.restricted else "everyone in the organisation"
        detail = {"restricted": f"{was} -> {data.restricted}"} if was != data.restricted else {}
        if added:
            detail["added"] = ", ".join(u.full_name for u in added)[:200]
        if gone:
            detail["removed"] = ", ".join(gone)[:200]
        audit(db, actor, "project.access_changed", "project", project.id, f"Access to {project.code}: {state}, {len(wanted)} members", detail,
              project_id=project.id)
    db.flush()
    return project_access(db, actor, project.id)
