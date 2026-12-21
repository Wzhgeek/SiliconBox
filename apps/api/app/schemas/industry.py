from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.extraction import GraphResponse


class IndustryDraftCreate(BaseModel):
    template_code: str | None = Field(default=None, max_length=64)
    document_ids: list[UUID] = Field(default_factory=list)
    title: str | None = Field(default=None, max_length=255)
    goal: str = Field(default="", max_length=4000)
    mode: Literal["rules", "ai"] = "rules"
    data: dict[str, Any] | None = None


class IndustryDraftUpdate(BaseModel):
    revision: int = Field(ge=1)
    data: dict[str, Any] | None = None
    title: str | None = Field(default=None, max_length=255)
    goal: str | None = Field(default=None, max_length=4000)
    mode: Literal["rules", "ai"] | None = None
    field_state: dict[str, Any] | None = None
    assumptions: list[dict[str, Any]] | None = None


class IndustryFreezeRequest(BaseModel):
    revision: int = Field(ge=1)
    assumptions: list[dict[str, Any]] = Field(default_factory=list)
    confirm: bool = True


class IndustryConditionInput(BaseModel):
    budget_fen: int = Field(ge=0, le=10**14)
    event_ids: list[str] = Field(default_factory=list, max_length=16)


class IndustryComparisonCreate(BaseModel):
    snapshot_id: UUID
    source_state_id: UUID | None = None
    conditions: IndustryConditionInput
    option_codes: list[Literal["A", "B", "C"]] = Field(default_factory=lambda: ["A", "B", "C"])
    objective: list[str] = Field(default_factory=lambda: ["min_shortfall", "min_incremental_cost"])
    mode: Literal["rules", "ai"] = "rules"


class IndustryReviewCreate(BaseModel):
    mode: Literal["rules", "ai"] = "rules"
    visible_roles: list[Literal["planner", "procurement", "quality", "delivery"]] = Field(default_factory=lambda: ["planner", "procurement", "quality", "delivery"])
    question: str | None = Field(default=None, max_length=1000)


class IndustryDecisionCreate(BaseModel):
    comparison_id: UUID
    expected_revision: int = Field(ge=1)
    option_code: Literal["A", "B", "C"]
    reason: str = Field(default="", max_length=4000)


class IndustryActionUpdate(BaseModel):
    owner: str | None = Field(default=None, max_length=96)
    due_at: datetime | None = None
    status: Literal["pending", "in_progress", "done", "blocked"] | None = None
    dependency_json: list[str] | None = None


class IndustryOrderOutcome(BaseModel):
    order_id: str | None = Field(default=None, max_length=96)
    actual_delivery: int = Field(ge=0, le=10**12)
    reason: str | None = Field(default=None, max_length=1000)


class IndustryOutcomeCreate(BaseModel):
    order_deliveries: list[IndustryOrderOutcome] = Field(default_factory=list, max_length=100)
    actual_delivery: int | None = Field(default=None, ge=0, le=10**12)
    actual_cost_fen: int | None = Field(default=None, ge=0, le=10**14)
    reason: str | None = Field(default=None, max_length=1000)
    note: str | None = Field(default=None, max_length=4000)


class IndustryReportCreate(BaseModel):
    format: Literal["markdown", "md"] = "markdown"


class IndustrySourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    span_key: str
    label: str
    source_ref: str
    excerpt: str
    status: str
    locator_json: dict[str, Any]


class IndustryEvidenceCoverage(BaseModel):
    code: str
    label: str | None = None
    source: str | None = None
    document_id: str | None = None
    node_count: int = Field(default=0, ge=0)


class IndustryGraphSeedResponse(BaseModel):
    """Result of POST /projects/{id}/industry/hb01/graph."""

    template_code: Literal["HB-01"] = "HB-01"
    seeded: bool
    document_count: int = Field(ge=0)
    graph: GraphResponse
    created_documents: int = 0
    updated_documents: int = 0
    created_nodes: int = 0
    updated_nodes: int = 0
    created_edges: int = 0
    updated_edges: int = 0
    evidence_coverage: list[IndustryEvidenceCoverage] = Field(default_factory=list)
