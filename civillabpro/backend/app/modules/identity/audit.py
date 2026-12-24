"""The audit trail's one writer, shared by the identity services and every other module (through ``identity.service.audit``)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.identity.models import AuditLog, User


def audit(db: Session, user: User, action: str, entity_type: str, entity_id: uuid.UUID | None, summary: str, detail: dict[str, Any] | None = None,
          project_id: uuid.UUID | None = None) -> None:
    """Record a change. ``project_id`` names the project it belongs to, if any: the entry is then shown only to those who may open it."""
    db.add(AuditLog(org_id=user.org_id, user_id=user.id, user_name=user.full_name, action=action, entity_type=entity_type,
                    entity_id=entity_id, project_id=project_id, summary=summary[:300], detail=detail or {}))
