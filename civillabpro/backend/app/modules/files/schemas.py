from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: str
    media_type: str
    size: int
    sha256: str
    uploaded_by_name: str
    created_at: datetime
    updated_at: datetime


class FileUpdate(BaseModel):
    """A new name or description; the contents of a file are not changed (upload the new version as a file of its own)."""

    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=2000)


class FileList(BaseModel):
    items: list[FileOut]
    total_size: int
    max_size: int  # the largest file one upload may carry, in bytes
