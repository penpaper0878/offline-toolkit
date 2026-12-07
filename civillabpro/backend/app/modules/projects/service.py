from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Invalid, NotFound
from app.modules.identity.models import User
from app.modules.identity.service import audit
from app.modules.projects.models import Project
from app.modules.projects.schemas import ProjectCreate, ProjectUpdate


def get_project(db: Session, org_id: uuid.UUID, project_id: uuid.UUID) -> Project:
    """Fetch a project of this organisation. Another tenant's project reads as not found."""
    project = db.get(Project, project_id)
    if project is None or project.org_id != org_id:
        raise NotFound("Project not found.")
    return project


def list_projects(db: Session, org_id: uuid.UUID, q: str = "", status: str | None = None, limit: int = 50, offset: int = 0) -> tuple[list[Project], int]:
    stmt = select(Project).where(Project.org_id == org_id)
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
    audit(db, actor, "project.created", "project", project.id, f"Project {project.code} {project.name} created")
    return project


REQUIRED = {"code": "job number", "name": "project name", "project_type": "type", "status": "status"}
CLEARABLE = ("client", "location", "state", "description")


def update_project(db: Session, actor: User, project_id: uuid.UUID, data: ProjectUpdate) -> Project:
    """Change the fields sent. The audit records each field that changed, as it was and as it is."""
    project = get_project(db, actor.org_id, project_id)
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
          {k: f"{'' if was[k] is None else was[k]} -> {'' if v is None else v}"[:200] for k, v in changed.items()})
    return project


def delete_project(db: Session, actor: User, project_id: uuid.UUID) -> None:
    project = get_project(db, actor.org_id, project_id)
    audit(db, actor, "project.deleted", "project", project.id, f"Project {project.code} {project.name} deleted")
    db.delete(project)
