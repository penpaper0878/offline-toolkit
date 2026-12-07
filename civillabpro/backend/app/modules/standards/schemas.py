from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.standards.domain.citation import normalise_clause

Status = Literal["current", "under_revision", "superseded", "withdrawn", "not_checked"]
Kind = Literal["code_of_practice", "specification", "handbook", "method_of_measurement", "other"]


def clause_key(value: str) -> str:
    """A clause as the library files it, or "" for the standard as a whole."""
    v = value.strip()
    if not v:
        return ""
    key = normalise_clause(v)
    if key is None:
        raise ValueError(f"{v!r} is not a clause: write it as Cl. 26.5.1.1, Table 19, Fig. 4, Annex D or Annex D-1.2")
    return key


class AmendmentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    no: str = Field(min_length=1, max_length=10)
    date: str = Field("", max_length=60)
    note: str = Field("", max_length=2000)
    clauses: list[str] = Field(default_factory=list, max_length=200)

    @field_validator("clauses")
    @classmethod
    def _clauses(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for c in v:
            k = clause_key(c)
            if k and k not in out:
                out.append(k)
        return out


class StandardIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    designation: str = Field(min_length=2, max_length=60)
    year: int | None = Field(None, ge=1900, le=2100)
    title: str = Field(min_length=1, max_length=300)
    kind: Kind = "code_of_practice"
    body: str = Field("Bureau of Indian Standards", max_length=120)
    committee: str = Field("", max_length=40)
    status: Status = "not_checked"
    reaffirmed: int | None = Field(None, ge=1900, le=2100)
    superseded_by: str = Field("", max_length=80)
    amendments: list[AmendmentIn] = Field(default_factory=list, max_length=100)
    checked_on: date | None = None
    notes: str = Field("", max_length=20_000)


class StandardUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    designation: str | None = Field(None, min_length=2, max_length=60)
    year: int | None = Field(None, ge=1900, le=2100)
    title: str | None = Field(None, min_length=1, max_length=300)
    kind: Kind | None = None
    body: str | None = Field(None, max_length=120)
    committee: str | None = Field(None, max_length=40)
    status: Status | None = None
    reaffirmed: int | None = Field(None, ge=1900, le=2100)
    superseded_by: str | None = Field(None, max_length=80)
    amendments: list[AmendmentIn] | None = Field(None, max_length=100)
    checked_on: date | None = None
    notes: str | None = Field(None, max_length=20_000)


class AmendmentOut(BaseModel):
    no: str
    date: str
    note: str
    clauses: list[str]


class StandardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str = ""  # "IS 456:2000"
    designation: str
    year: int | None
    title: str
    kind: str
    body: str
    committee: str
    status: str
    reaffirmed: int | None
    superseded_by: str
    amendments: list[AmendmentOut]
    checked_on: date | None
    notes: str
    used_for: str
    built_in: bool
    created_at: datetime
    updated_at: datetime
    cited_clauses: int = 0  # clauses the installed engines cite
    clause_entries: int = 0  # clauses the organisation has entered
    note_count: int = 0
    check_due: bool = False  # its status wants checking again: relied on, and undated or checked over a year ago (STD-007)


class ClauseRow(BaseModel):
    """A clause in a standard's index: entered by the organisation, cited by the engines, noted, or amended."""

    clause: str
    title: str = ""
    has_summary: bool = False
    elements: list[str] = []  # element types whose engines cite it
    note_count: int = 0
    amended_by: list[str] = []  # amendment numbers
    bookmarked: bool = False


class StandardDetail(StandardOut):
    clauses: list[ClauseRow] = []
    bookmarked: bool = False  # the standard itself, by the reader


class ClauseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field("", max_length=300)
    summary: str = Field("", max_length=50_000)


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clause: str = Field("", max_length=60)
    body: str = Field(min_length=1, max_length=10_000)

    @field_validator("clause")
    @classmethod
    def _clause(cls, v: str) -> str:
        return clause_key(v)


class NoteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=10_000)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    standard_id: uuid.UUID
    clause: str
    body: str
    author_id: uuid.UUID | None
    author_name: str
    created_at: datetime
    updated_at: datetime
    mine: bool = False


class BookmarkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field("", max_length=300)


class BookmarkOut(BaseModel):
    id: uuid.UUID
    standard_id: uuid.UUID
    standard: str  # "IS 456:2000"
    standard_title: str
    clause: str
    clause_title: str = ""
    note: str
    created_at: datetime


class StandardRef(BaseModel):
    id: uuid.UUID
    key: str
    title: str
    status: str
    superseded_by: str


class CitedBy(BaseModel):
    element_type: str
    element_title: str


class DesignCitation(BaseModel):
    """A design of the organisation whose calculation cites the clause."""

    design_id: uuid.UUID
    name: str
    element_type: str
    element_title: str
    project_id: uuid.UUID
    project_code: str
    project_name: str
    status: str
    review_status: str
    details: list[str]  # the sub-clauses cited: "(a)", "Note 1"
    titles: list[str]  # the steps and checks that cite it


class ClauseDetail(BaseModel):
    standard: StandardRef
    clause: str  # "" for the standard as a whole
    title: str
    summary: str
    updated_by_name: str
    updated_at: datetime | None
    cited_by: list[CitedBy]
    uses: list[str]  # the engines' step and check titles that cite it
    amended_by: list[AmendmentOut]
    notes: list[NoteOut]
    bookmark: BookmarkOut | None
    designs: list[DesignCitation]
    designs_total: int
    designs_scanned: int


class FileIn(BaseModel):
    """A CSV or Excel file read by the client: CSV as text, Excel as base64."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=200)
    content: str | None = Field(None, max_length=5_000_000)
    content_base64: str | None = Field(None, max_length=8_000_000)


class ImportResult(BaseModel):
    added: list[str]
    updated: list[str]
    skipped: list[str]  # "row 7: no title", and so on


class BuiltInResult(BaseModel):
    added: list[str]
    present: list[str]


class SearchHit(BaseModel):
    standard_id: uuid.UUID
    standard: str
    clause: str  # "" for a hit on the standard itself
    title: str
    snippet: str
    found_in: Literal["standard", "clause", "note", "engines"]


class SearchResult(BaseModel):
    hits: list[SearchHit]
    total: int


class ResolvedCitation(BaseModel):
    standard: str  # as cited: "IS 456:2000"
    clause: str
    detail: str
    standard_id: uuid.UUID | None  # None where the register has no such edition
    title: str = ""
    built_in: bool = False  # the edition is in the built-in register, so loading it would add it


class ResolveResult(BaseModel):
    ref: str
    citations: list[ResolvedCitation]
