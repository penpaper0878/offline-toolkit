from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_ITEMS = 300  # documents on one transmittal


class RevisionIn(BaseModel):
    """A revision: a file of the project (``file_id``), or the calculation report of one of its designs (``design_id``), rendered
    now and kept as a file. Without a code, the one after the last is taken; without a date, today."""

    model_config = ConfigDict(extra="forbid")
    code: str | None = Field(None, max_length=40)
    status: str = Field(max_length=40)
    revised_on: date | None = None
    note: str = Field("", max_length=4000)
    file_id: uuid.UUID | None = None
    design_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _one_source(self) -> RevisionIn:
        if (self.file_id is None) == (self.design_id is None):
            raise ValueError("Give the revision either a file of the project or a design whose calculation it is, not both.")
        return self


class DocumentIn(BaseModel):
    """A document registered with its first revision. Without a number, the next free one of its kind is given."""

    model_config = ConfigDict(extra="forbid")
    number: str | None = Field(None, max_length=200)
    title: str = Field(min_length=1, max_length=300)
    kind: str = Field(max_length=40)
    revision: RevisionIn


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    number: str | None = Field(None, max_length=200)
    title: str | None = Field(None, min_length=1, max_length=300)
    kind: str | None = Field(None, max_length=40)


class RevisionUpdate(BaseModel):
    """What may change in a revision until it is sent: its status, date and note. Its code and file do not: delete it and add it again."""

    model_config = ConfigDict(extra="forbid")
    status: str | None = Field(None, max_length=40)
    revised_on: date | None = None
    note: str | None = Field(None, max_length=4000)


class FileBrief(BaseModel):
    id: uuid.UUID
    name: str
    media_type: str
    size: int
    sha256: str


class SentOn(BaseModel):
    transmittal_id: uuid.UUID
    reference: str
    issued_at: datetime | None
    to: str


class RevisionOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    seq: int
    code: str
    status: str
    revised_on: date
    note: str
    file: FileBrief
    source: dict[str, Any]
    created_by_name: str
    created_at: datetime
    current: bool
    sent: list[SentOn]


class DocumentOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    number: str
    title: str
    kind: str
    created_by_name: str
    created_at: datetime
    updated_at: datetime
    current: RevisionOut
    revisions: list[RevisionOut]  # newest first
    next_code: str  # the code the next revision is offered; empty when it is to be entered
    sent: bool  # some revision of it went out on an issued transmittal: its number is fixed and it is not deleted


class DocumentList(BaseModel):
    items: list[DocumentOut]
    suggested: dict[str, str]  # kind: the next free number of that kind


class ItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: uuid.UUID
    copies: int = Field(0, ge=0, le=99)


class TransmittalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to_name: str = Field("", max_length=200)
    to_organisation: str = Field("", max_length=200)
    address: str = Field("", max_length=1000)
    purpose: str = Field(max_length=40)
    remarks: str = Field("", max_length=4000)
    items: list[ItemIn] = Field(default_factory=list, max_length=MAX_ITEMS)


class TransmittalUpdate(BaseModel):
    """A draft's changes; ``items``, when given, replace the list."""

    model_config = ConfigDict(extra="forbid")
    to_name: str | None = Field(None, max_length=200)
    to_organisation: str | None = Field(None, max_length=200)
    address: str | None = Field(None, max_length=1000)
    purpose: str | None = Field(None, max_length=40)
    remarks: str | None = Field(None, max_length=4000)
    items: list[ItemIn] | None = Field(None, max_length=MAX_ITEMS)


class ReceiptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    received_by: str = Field(min_length=1, max_length=200)
    received_on: date


class ItemOut(BaseModel):
    """A document on a transmittal: for a draft as it stands now, for an issued one as it was sent."""

    document_id: uuid.UUID | None  # None: the document has been deleted since (a draft never lists one)
    number: str
    title: str
    kind: str
    copies: int
    revision_id: uuid.UUID | None
    code: str
    status: str
    revised_on: date | None
    file: FileBrief | None


class TransmittalOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    number: int
    reference: str
    to_name: str
    to_organisation: str
    address: str
    purpose: str
    remarks: str
    status: str
    items: list[ItemOut]
    problems: list[str]  # a draft: why it may not be issued yet
    prepared_by_name: str
    issued_by_name: str
    issued_at: datetime | None
    received_by: str
    received_on: date | None
    receipt_recorded_by_name: str
    created_at: datetime
    updated_at: datetime


class TransmittalSummary(BaseModel):
    id: uuid.UUID
    number: int
    reference: str
    to: str
    purpose: str
    status: str
    documents: int
    issued_at: datetime | None
    received_on: date | None
    updated_at: datetime
