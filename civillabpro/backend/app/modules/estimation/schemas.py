from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# ----------------------------------------------------------------------------- schedules of rates


class SorBookImport(BaseModel):
    """A schedule of rates read from a CSV or Excel file by the client: CSV as text, Excel as base64."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    authority: str = Field("", max_length=120)
    state: str = Field("", max_length=60)
    year: int | None = Field(None, ge=1950, le=2100)
    filename: str = Field(min_length=1, max_length=200)
    content: str | None = Field(None, max_length=20_000_000)
    content_base64: str | None = Field(None, max_length=30_000_000)


class SorBookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    authority: str
    state: str
    year: int | None
    source_name: str
    created_at: datetime
    item_count: int = 0


class SorImportResult(BaseModel):
    book: SorBookOut
    imported: int
    headings: int
    skipped: list[str]  # "row 12: no rate", and so on


class SorItemOut(BaseModel):
    id: uuid.UUID
    item_code: str
    chapter: str
    description: str
    unit: str
    rate: float


class SorItemPage(BaseModel):
    items: list[SorItemOut]
    total: int


# ----------------------------------------------------------------------------- rate analyses


class AnalysisLineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["material", "labour", "plant", "sundries"]
    description: str = Field(min_length=1, max_length=300)
    unit: str = Field("", max_length=20)
    quantity: float = Field(ge=0, le=1e7)
    rate: float = Field(ge=0, le=1e9)
    item_code: str = Field("", max_length=40, description="The schedule code of a basic rate, by which the line is repriced")
    book_title: str = Field("", max_length=200, description="The schedule the rate was taken from; blank for a rate entered")


class RateAnalysisIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=300)
    unit: str = Field(min_length=1, max_length=20)
    output_qty: float = Field(1.0, gt=0, le=1e6, description="The quantity of the item the lines produce")
    water_pct: float = Field(1.0, ge=0, le=10)
    overheads_profit_pct: float = Field(15.0, ge=0, le=50)
    lines: list[AnalysisLineIn] = Field(default_factory=list, max_length=200)


class RepriceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    book_id: uuid.UUID
    analysis_ids: list[uuid.UUID] | None = Field(None, max_length=1000, description="Leave out for every analysis")
    apply: bool = Field(False, description="False to see what would change")


class RepriceLine(BaseModel):
    description: str
    item_code: str
    old_rate: float
    new_rate: float | None
    schedule_unit: str
    status: Literal["repriced", "same", "missing", "unit"]  # rate changed, unchanged, code not in the schedule, unit differs


class RepriceAnalysis(BaseModel):
    id: uuid.UUID
    title: str
    unit: str
    old_rate: float
    new_rate: float
    lines: list[RepriceLine]  # the lines with a schedule code


class RepriceOut(BaseModel):
    book_id: uuid.UUID
    book_title: str
    applied: bool
    analyses: list[RepriceAnalysis]  # those with at least one line coded
    not_linked: int  # analyses with no line coded, left as they are


class RateAnalysisOut(RateAnalysisIn):
    id: uuid.UUID
    rate: float
    result: dict[str, Any]  # material, labour, plant, sundries, cost, water, overheads_profit, total, rate; lines: each line's amount
    updated_at: datetime


# ----------------------------------------------------------------------------- estimates


class Measurement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field("", max_length=300)
    nos: float = Field(1.0, ge=0, le=1e6)
    length: float | None = Field(None, ge=0, le=1e5)
    breadth: float | None = Field(None, ge=0, le=1e5)
    depth: float | None = Field(None, ge=0, le=1e5)
    deduct: bool = False


class RateSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["sor", "analysis", "manual"] = "manual"
    sor_item_id: uuid.UUID | None = None
    book_title: str = Field("", max_length=200)
    item_code: str = Field("", max_length=40)
    analysis_id: uuid.UUID | None = None


class DesignLink(BaseModel):
    """A quantity taken from a design's result, a member's fixed quantity or a line of the design's own (D104); the revision and
    value it was taken at, the design's name and the quantity's description and unit are recorded."""

    model_config = ConfigDict(extra="forbid")

    design_id: uuid.UUID
    key: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$",
                     description="concrete_m3, formwork_m2, steel_kg, pcc_m3, excavation_m3, backfill_m3, or a key of the design's lines")
    revision: int | None = None
    value: float | None = None
    label: str = Field("", max_length=200)
    what: str = Field("", max_length=200, description="The quantity's description as the design reported it when taken")
    unit: str = Field("", max_length=16, description="The design's unit for it when taken")


class EstimateItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=40)
    item_no: str = Field("", max_length=20)
    description: str = Field(min_length=1, max_length=4000)
    unit: str = Field(min_length=1, max_length=20)
    rate: float = Field(ge=0, le=1e9)
    rate_source: RateSource = Field(default_factory=RateSource)
    quantity_mode: Literal["measured", "design", "direct"] = "direct"
    quantity: float = Field(0.0, ge=-1e9, le=1e9)
    measurements: list[Measurement] = Field(default_factory=list, max_length=500)
    design: DesignLink | None = None


class AdditionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=120)
    pct: float = Field(ge=-100, le=100)


class EstimateDoc(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[EstimateItem] = Field(default_factory=list, max_length=2000)
    additions: list[AdditionIn] = Field(default_factory=list, max_length=20)
    # the reason for each deviation of this revision from the one before, by item identifier (EST-012, interpretation 215)
    reasons: dict[Annotated[str, StringConstraints(min_length=1, max_length=40)], Annotated[str, StringConstraints(max_length=1000)]] = Field(
        default_factory=dict, max_length=4000)


class EstimateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)


class EstimateSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    notes: str = Field("", max_length=4000)
    doc: EstimateDoc


class EstimateSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    status: str
    revision: int
    total: float = 0.0
    item_count: int = 0
    prepared_by_name: str
    issued_by_name: str
    issued_at: datetime | None
    updated_at: datetime


class EstimateOut(EstimateSummary):
    notes: str
    doc: EstimateDoc
    result: dict  # type: ignore[type-arg]  # quantities, amounts, abstract, stale design links


class EstimateRevisionSummary(BaseModel):
    """A revision in the estimate's history: an issued one as recorded, or the current one."""

    revision: int
    title: str
    status: Literal["draft", "issued"]
    current: bool
    total: float
    item_count: int
    prepared_by_name: str
    issued_by_name: str
    issued_at: datetime | None
    notes: str


class EstimateHistory(BaseModel):
    estimate_id: uuid.UUID
    title: str
    revisions: list[EstimateRevisionSummary]  # newest first
    not_kept: list[int]  # earlier revisions issued before the history was kept


class RevisionSide(BaseModel):
    no: str
    quantity: float
    rate: float
    amount: float


class CompareLineOut(BaseModel):
    item_id: str
    kind: Literal["added", "omitted", "changed", "unchanged"]
    no: str
    description: str
    unit: str
    unit_a: str | None
    a: RevisionSide | None
    b: RevisionSide | None
    quantity_change: float | None
    rate_change: float | None
    change: float
    excess: float
    saving: float
    reason: str | None = None  # the reasons given for this line's deviation (EST-012)


class AbstractLineOut(BaseModel):
    label: str
    pct_a: float | None
    pct_b: float | None
    a: float | None
    b: float | None
    excess: float
    saving: float


class EstimateComparison(BaseModel):
    estimate_id: uuid.UUID
    title: str
    rev_a: int
    rev_b: int
    status_a: Literal["draft", "issued"]
    status_b: Literal["draft", "issued"]
    lines: list[CompareLineOut]
    abstract: list[AbstractLineOut]
    excess: float  # the items' excesses together
    saving: float
    change: float  # of the figure carried, to the rupee
    change_pct: float | None
    counts: dict[str, int]


class DesignLine(BaseModel):
    """A line of a design's own quantities (D104): a sewer network's pipes of one bore, its excavation in one stage of depth."""

    key: str
    label: str
    unit: str
    value: float


class DesignQuantities(BaseModel):
    design_id: uuid.UUID
    name: str
    element_type: str
    title: str
    revision: int
    status: str
    members: int = Field(1, description="The members the design is for (STR-028); its quantities are for all of them")
    quantities: dict[str, float]
    lines: list[DesignLine] = Field(default_factory=list, description="The design's own lines, each with its description and unit")


# ----------------------------------------------------------------------------- measurement book


class MbEntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(min_length=1, max_length=40)
    measured_on: date
    location: str = Field("", max_length=300)
    lines: list[Measurement] = Field(min_length=1, max_length=200)


class MbLinesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lines: list[Measurement] = Field(max_length=200)


class MbEntryOut(BaseModel):
    id: uuid.UUID
    entry_no: int
    item_id: str
    measured_on: date
    location: str
    lines: list[Measurement]
    line_quantities: list[float]
    quantity: float
    status: Literal["recorded", "checked"]
    measured_by_name: str
    checked_by_name: str
    checked_at: datetime | None
    updated_at: datetime
    billed: bool = False  # paid by a passed bill
    bill_no: int | None = None  # the passed bill that paid it


class ItemProgressOut(BaseModel):
    item_id: str
    no: str
    description: str
    unit: str
    rate: float
    in_estimate: bool  # False for an item measured but no longer in the estimate's current revision
    estimated: float
    measured: float
    checked: float
    balance: float
    excess: float
    percent: float | None
    value_measured: float
    value_checked: float
    value_excess: float
    entries: int


class MeasurementBook(BaseModel):
    estimate_id: uuid.UUID
    open: bool  # entries can be recorded: the estimate is issued, or is a revision of an issued one, and the book not closed
    closed: bool = False  # the final bill is passed
    entries: list[MbEntryOut]
    items: list[ItemProgressOut]
    value_measured: float
    value_checked: float
    value_excess: float


# ----------------------------------------------------------------------------- bills


class DeductionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=120)
    pct: float = Field(ge=0, le=100)


class BillIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["running", "final"] = "running"
    upto: date
    premium_pct: float = Field(0.0, ge=-100, le=100, description="Tender premium: above the estimate positive, below negative")
    deductions: list[DeductionIn] = Field(default_factory=list, max_length=20)
    notes: str = Field("", max_length=4000)


class BillSummary(BaseModel):
    id: uuid.UUID
    estimate_id: uuid.UUID
    number: int
    kind: Literal["running", "final"]
    upto: date
    status: Literal["draft", "passed"]
    net: float
    prepared_by_name: str
    passed_by_name: str
    passed_at: datetime | None
    updated_at: datetime


class BillOut(BillSummary):
    premium_pct: float
    deductions: list[DeductionIn]
    notes: str
    figures: dict[str, Any]  # lines, value_upto, premium_upto, total_upto, total_prev, this_bill, deductions, deducted, net, net_rounded, words
    entries: list[int]  # the measurement book entries the bill pays
    left_out: int  # entries it leaves unpaid: up to its date and not checked (running); any not paid (final)
