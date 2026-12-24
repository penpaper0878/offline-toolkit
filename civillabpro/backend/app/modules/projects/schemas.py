from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ProjectType = Literal["building", "water_supply", "sewerage", "highway", "bridge", "irrigation", "industrial", "other"]
ProjectStatus = Literal["planning", "active", "on_hold", "completed"]


class ProjectBase(BaseModel):
    code: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9 _./-]*$", description="Job number")
    name: str = Field(min_length=2, max_length=200)
    client: str = Field("", max_length=200)
    location: str = Field("", max_length=200)
    state: str = Field("", max_length=60)
    project_type: ProjectType = "building"
    status: ProjectStatus = "active"
    description: str = Field("", max_length=4000)
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def _dates(self) -> ProjectBase:
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("The end date is before the start date.")
        return self


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    """Only the fields sent change. The job number, name, type and status cannot be removed; the other texts and the dates clear to empty."""

    code: str | None = Field(None, min_length=1, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9 _./-]*$", description="Job number")
    name: str | None = Field(None, min_length=2, max_length=200)
    client: str | None = Field(None, max_length=200)
    location: str | None = Field(None, max_length=200)
    state: str | None = Field(None, max_length=60)
    project_type: ProjectType | None = None
    status: ProjectStatus | None = None
    description: str | None = Field(None, max_length=4000)
    start_date: date | None = None
    end_date: date | None = None


class ProjectOut(ProjectBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    design_count: int = 0
    restricted: bool = False


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: uuid.UUID
    full_name: str
    designation: str
    role: str
    role_label: str = ""
    is_active: bool


class ProjectAccessOut(BaseModel):
    """Who may open the project. ``managers`` are the owners and administrators, who open every project; ``can_manage`` says whether
    the reader may change this."""

    restricted: bool
    members: list[MemberOut]
    managers: list[MemberOut]
    can_manage: bool


class ProjectAccessIn(BaseModel):
    """The whole setting: open to the organisation, or restricted to ``members`` (users of the organisation). The members are kept
    while the project is open, so restricting it again restores them."""

    restricted: bool
    members: list[uuid.UUID] = Field(default_factory=list, max_length=500)


class ProjectPage(BaseModel):
    items: list[ProjectOut]
    total: int
