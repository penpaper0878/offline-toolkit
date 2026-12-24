"""The project archive: a portable JSON file of one project, its designs and their revision history, its estimates and its files.

Version 2 adds the estimates with their measurement books (and each design's reference, to which their quantities link), version 3
the checker of a superseded revision, version 4 the project's files (contents in base64), version 5 the document register and the
transmittals (PLAT-013), which name their files by reference; files of every earlier version still import. A reader refuses a format or version it does not know. Results travel as they were calculated, with the engine
version that made them, so an issued calculation can be reproduced wherever the archive is opened.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.projects.schemas import ProjectBase, ProjectOut

FORMAT = "civillabpro.project"
FORMAT_VERSION = 5  # 3: a superseded design revision names its checker; 4: the project's files; 5: the document register
MAX_DESIGNS = 2000
MAX_ESTIMATES = 500
MAX_FILES = 1000
MAX_DOCUMENTS = 2000
MAX_TRANSMITTALS = 2000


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


class FileRecord(BaseModel):
    """One of the project's files (format 4 on), its contents in base64, checked against the size and digest on import."""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=255)
    description: str = Field("", max_length=2000)
    size: int = Field(ge=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    ref: str | None = Field(None, max_length=40)  # format 5: the file's identifier where it was exported; a document's revision names it
    data: str = Field(description="the contents, base64")
    uploaded_by_name: str = Field("", max_length=200)
    created_at: datetime


class DocumentRevisionRecord(BaseModel):
    """A revision in the document register (format 5): its file named by the file's ``ref``."""

    model_config = ConfigDict(extra="forbid")
    seq: int = Field(ge=0)
    code: str = Field(min_length=1, max_length=12)
    status: str = Field(max_length=20)
    revised_on: date
    note: str = Field("", max_length=4000)
    file_ref: str = Field(min_length=1, max_length=40)
    source: dict[str, Any]
    created_by_name: str = Field("", max_length=200)
    created_at: datetime


class DocumentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    number: str = Field(min_length=1, max_length=60)
    title: str = Field(min_length=1, max_length=300)
    kind: str = Field(max_length=20)
    created_by_name: str = Field("", max_length=200)
    created_at: datetime
    updated_at: datetime
    revisions: list[DocumentRevisionRecord] = Field(min_length=1, max_length=500)


class TransmittalItemRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document: str = Field(min_length=1, max_length=60)  # its number
    position: int = Field(ge=0)
    copies: int = Field(0, ge=0, le=99)
    revision: str | None = Field(None, max_length=12)  # the code it sent; none for a draft


class TransmittalRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    number: int = Field(ge=1)
    reference: str = Field(min_length=1, max_length=80)
    to_name: str = Field("", max_length=200)
    to_organisation: str = Field("", max_length=200)
    address: str = Field("", max_length=1000)
    purpose: str = Field(max_length=20)
    remarks: str = Field("", max_length=4000)
    status: Literal["draft", "issued"]
    sent: dict[str, Any] = Field(default_factory=dict)  # issued: what it sent, as it went out
    prepared_by_name: str = Field("", max_length=200)
    issued_by_name: str = Field("", max_length=200)
    issued_at: datetime | None = None
    received_by: str = Field("", max_length=200)
    received_on: date | None = None
    receipt_recorded_by_name: str = Field("", max_length=200)
    created_at: datetime
    updated_at: datetime
    items: list[TransmittalItemRecord] = Field(default_factory=list, max_length=300)


class ProjectArchive(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["civillabpro.project"]
    format_version: Literal[1, 2, 3, 4, 5]
    app_version: str = Field(max_length=40)
    exported_at: datetime
    organization: str = Field("", max_length=200)
    exported_by: str = Field("", max_length=200)
    project: ProjectRecord
    designs: list[DesignRecord] = Field(default_factory=list, max_length=MAX_DESIGNS)
    estimates: list[EstimateRecord] = Field(default_factory=list, max_length=MAX_ESTIMATES)
    files: list[FileRecord] = Field(default_factory=list, max_length=MAX_FILES)
    documents: list[DocumentRecord] = Field(default_factory=list, max_length=MAX_DOCUMENTS)  # format 5 on
    transmittals: list[TransmittalRecord] = Field(default_factory=list, max_length=MAX_TRANSMITTALS)


class ImportResult(BaseModel):
    project: ProjectOut
    designs: int
    revisions: int
    estimates: int = 0
    files: int = 0
    documents: int = 0
    transmittals: int = 0
    code_changed: bool
    note: str
