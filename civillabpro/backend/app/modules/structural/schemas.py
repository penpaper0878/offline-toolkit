from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class KeyResult(BaseModel):
    label: str
    sym: str = ""
    value: float | str | None
    unit: str = ""
    dp: int = 2


class DesignResult(BaseModel):
    """What every structural engine returns, whatever the element."""

    element_type: str
    engine_version: str
    code_basis: list[str]
    status: Literal["ok", "not_ok", "stopped"]
    stop_message: str | None
    checks_passed: int
    checks_total: int
    max_utilisation: float | None
    key_results: list[KeyResult]
    data: dict[str, Any] = Field(description="Element-specific numbers, for hand checks and integrations")
    reinforcement: dict[str, Any] | None
    sheet: dict[str, Any] = Field(description="Calculation sheet: sections of steps and checks, plus flags")
    bbs: dict[str, Any] | None = Field(description="Bar bending schedule")
    quantities: dict[str, Any] | None
    drawing: dict[str, Any] | None = Field(description="Drawing model: views of primitives in millimetres")
    charts: list[dict[str, Any]] | None = Field(None, description="Charts: id, title, x and y axes, series of points (line or point)")


class FileFormatOut(BaseModel):
    format: str
    title: str
    extensions: list[str] = Field(default_factory=list, description="An import's: the file names it reads")
    suffix: str = Field("", description="An export's: the end of the file's name")


class ElementOut(BaseModel):
    type: str
    title: str
    description: str
    engine_version: str
    code_basis: list[str]
    limitations: list[str]
    defaults: dict[str, Any]
    input_schema: dict[str, Any]
    discipline: str = Field("structural", description="structural, water or sewerage (D93)")
    member: bool = Field(True, description="A structural member: the number of members and their marks, a schedule, quantities and a drawing")
    takeoff: bool = Field(False, description="A calculation that reports quantities for an estimate (D104); a member always does")
    imports: list[FileFormatOut] = Field(default_factory=list, description="Files of other programs the inputs are read from (D96)")
    exports: list[FileFormatOut] = Field(default_factory=list, description="Files of other programs a design is written as (D96)")


class ImportIn(BaseModel):
    name: str = Field("", max_length=255, description="The file's name, for the import's note")
    text: str = Field(max_length=20_000_000, description="The file's text, decoded by the client")


class ImportOut(BaseModel):
    values: dict[str, Any] = Field(description="The inputs read, to merge into the design's; nothing is saved")
    summary: list[str]
    notes: list[str]


class DesignSave(BaseModel):
    element_type: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    inputs: dict[str, Any]


class DesignUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    inputs: dict[str, Any] | None = None


class DesignSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    project_id: uuid.UUID
    element_type: str
    name: str
    status: str
    review_status: str
    revision: int
    engine_version: str
    max_utilisation: float | None
    designed_by_name: str
    approved_by_name: str
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DesignOut(DesignSummary):
    inputs: dict[str, Any]
    result: DesignResult


class RevisionOut(BaseModel):
    """A superseded revision as archived; `created_at` is when it was superseded."""

    model_config = ConfigDict(from_attributes=True)
    revision: int
    status: str
    review_status: str
    engine_version: str
    saved_by_name: str
    approved_by_name: str
    approved_at: datetime | None
    created_at: datetime


class DesignRevisionSummary(BaseModel):
    """One revision in a design's history, the current one or a superseded one (UI-011)."""

    revision: int
    current: bool
    status: str
    review_status: str
    engine_version: str = Field(description="The engine that worked this revision")
    saved_by_name: str
    saved_at: datetime | None = Field(description="When it was saved; null where the revision before it is missing from the record")
    approved_by_name: str = Field(description="Empty when not approved, or approved but not recorded (superseded before 0.9.0 with no audit entry)")
    approved_at: datetime | None
    superseded_at: datetime | None = Field(description="When the next revision was saved; null for the current revision")
    max_utilisation: float | None
    checks_passed: int | None
    checks_total: int | None


class DesignHistory(BaseModel):
    design_id: uuid.UUID
    element_type: str
    name: str
    revisions: list[DesignRevisionSummary]  # newest first, the current one first of all


class DesignRevisionOut(DesignRevisionSummary):
    inputs: dict[str, Any]
    result: dict[str, Any] = Field(description="As worked by the engine version named; not re-run")


class InputChangeOut(BaseModel):
    key: str
    group: str
    title: str
    unit: str
    a: list[str] = Field(description="The value's lines as the report prints them; 'not used' where the field does not show")
    b: list[str]


class ResultRowOut(BaseModel):
    label: str
    unit: str
    a: str
    b: str
    changed: bool


class CheckSideOut(BaseModel):
    ok: bool
    util: float | None
    lhs: float
    rhs: float
    shown: str = Field(description="The utilisation to two decimals, or the demand against the capacity where there is none")


class CheckRowOut(BaseModel):
    id: str
    ref: str
    title: str
    unit: str
    state: Literal["changed", "added", "removed", "same"]
    a: CheckSideOut | None
    b: CheckSideOut | None


class AmountRowOut(BaseModel):
    label: str
    unit: str
    a: float | None
    b: float | None
    change: float | None = Field(description="b - a, where both have it")
    dp: int


class DesignComparison(BaseModel):
    """Two revisions of a design side by side, each as its engine worked it then (STR-027)."""

    design_id: uuid.UUID
    element_type: str
    name: str
    a: DesignRevisionSummary
    b: DesignRevisionSummary
    inputs: list[InputChangeOut] = Field(description="The inputs that differ, in the element's order")
    results: list[ResultRowOut]
    checks: list[CheckRowOut] = Field(description="Every check of either revision, matched by its identifier")
    quantities: list[AmountRowOut]
    steel: list[AmountRowOut] = Field(description="The bar schedule's mass by diameter, then the total")
    counts: dict[str, int] = Field(description="Checks changed, added, removed, same and worse; inputs that differ")
