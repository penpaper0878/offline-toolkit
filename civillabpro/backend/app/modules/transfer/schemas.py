"""The project archive: a portable JSON file of one project, its designs and their revision history, and its estimates.

Version 2 adds the estimates with their measurement books (and each design's reference, to which their quantities link); version 1 files
still import. A reader
refuses a format or version it does not know. Results travel as they were calculated, with the engine
version that made them, so an issued calculation can be reproduced wherever the archive is opened.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.projects.schemas import ProjectBase, ProjectOut

FORMAT = "civillabpro.project"
FORMAT_VERSION = 3  # 3: a superseded design revision names its checker
MAX_DESIGNS = 2000
MAX_ESTIMATES = 500


class RevisionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=0)
    status: Literal["ok", "not_ok", "stopped"]
    review_status: Literal["draft", "approved"]
    engine_version: str = Field(min_length=1, max_length=20)
    inputs: dict[str, Any]
    result: dict[str, Any]
    saved_by_name: str = Field("", max_length=200)
    approved_by_name: str = Field("", max_length=200)  # format 3 on
    approved_at: datetime | None = None
    created_at: datetime  # when it was superseded


class DesignRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ref: str | None = Field(None, max_length=40)  # the design's identifier where it was exported: estimates link to it
    element_type: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    status: Literal["ok", "not_ok", "stopped"]
    review_status: Literal["draft", "approved"]
    revision: int = Field(ge=0)
    engine_version: str = Field(min_length=1, max_length=20)
    max_utilisation: float | None = None
    inputs: dict[str, Any]
    result: dict[str, Any]
    designed_by_name: str = Field("", max_length=200)
    approved_by_name: str = Field("", max_length=200)
    approved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    revisions: list[RevisionRecord] = Field(default_factory=list, max_length=500)


class MbEntryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entry_no: int = Field(ge=1)
    item_id: str = Field(min_length=1, max_length=40)
    measured_on: date
    location: str = Field("", max_length=300)
    lines: list[dict[str, Any]] = Field(min_length=1, max_length=200)
    status: Literal["recorded", "checked"]
    measured_by_name: str = Field("", max_length=200)
    checked_by_name: str = Field("", max_length=200)
    checked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    bill_no: int | None = Field(None, ge=1)  # the passed bill that paid it


class BillRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    number: int = Field(ge=1)
    kind: Literal["running", "final"]
    upto: date
    status: Literal["draft", "passed"]
    doc: dict[str, Any]  # premium_pct and deductions; a passed bill's figures and the entries it paid, as passed
    notes: str = Field("", max_length=4000)
    prepared_by_name: str = Field("", max_length=200)
    passed_by_name: str = Field("", max_length=200)
    passed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class EstimateRevisionRecord(BaseModel):
    """An issued revision of an estimate, as recorded when it was issued (EST-008)."""

    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=200)
    doc: dict[str, Any]
    result: dict[str, Any]  # its figures as issued
    notes: str = Field("", max_length=4000)
    prepared_by_name: str = Field("", max_length=200)
    issued_by_name: str = Field("", max_length=200)
    issued_at: datetime | None = None
    created_at: datetime


class EstimateRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    status: Literal["draft", "issued"]
    revision: int = Field(ge=0)
    doc: dict[str, Any]
    notes: str = Field("", max_length=4000)
    prepared_by_name: str = Field("", max_length=200)
    issued_by_name: str = Field("", max_length=200)
    issued_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    measurements: list[MbEntryRecord] = Field(default_factory=list, max_length=20_000)  # its measurement book
    bills: list[BillRecord] = Field(default_factory=list, max_length=1000)  # running account and final bills
    revisions: list[EstimateRevisionRecord] = Field(default_factory=list, max_length=1000)  # issued revisions as recorded


class ProjectRecord(ProjectBase):
    model_config = ConfigDict(extra="forbid")
    start_date: date | None = None
    end_date: date | None = None


class ProjectArchive(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["civillabpro.project"]
    format_version: Literal[1, 2, 3]
    app_version: str = Field(max_length=40)
    exported_at: datetime
    organization: str = Field("", max_length=200)
    exported_by: str = Field("", max_length=200)
    project: ProjectRecord
    designs: list[DesignRecord] = Field(default_factory=list, max_length=MAX_DESIGNS)
    estimates: list[EstimateRecord] = Field(default_factory=list, max_length=MAX_ESTIMATES)


class ImportResult(BaseModel):
    project: ProjectOut
    designs: int
    revisions: int
    estimates: int = 0
    code_changed: bool
    note: str
