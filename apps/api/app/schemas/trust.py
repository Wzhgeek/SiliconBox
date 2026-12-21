"""Schemas for the read-only Trust API.

The Trust API reports which records already exist for a simulation run.  It
never scores, ranks or verifies the run; every field below is derived from
stored database facts.
"""

from __future__ import annotations

from datetime import datetime
from datetime import timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from pydantic import Field
from pydantic import field_serializer

TRUST_SCHEMA_VERSION = "1.0"
TRUST_DISCLAIMER = "基于已登记记录，可回到证据、版本与运行记录逐项核对。"


class TrustRunInfo(BaseModel):
    run_name: str
    status: str
    scenario_type: str
    current_round: int
    max_rounds: int
    stop_reason: str | None = None
    scenario_id: UUID | None = None
    scenario_version_no: int | None = None
    parent_run_id: UUID | None = None
    based_on_branch_id: UUID | None = None


class TrustWorldStateItem(BaseModel):
    id: UUID
    round_no: int
    state_hash: str | None = None
    is_checkpoint: bool


class TrustModelCalls(BaseModel):
    total: int = 0
    succeeded: int = 0
    fallback_used: int = 0
    providers: list[str] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    total_tokens: int = 0


class TrustReproducibility(BaseModel):
    config_fingerprint: str
    scenario_snapshot_present: bool
    world_states: list[TrustWorldStateItem] = Field(default_factory=list)
    model_calls: TrustModelCalls = Field(default_factory=TrustModelCalls)
    input_document_count: int = 0
    # Project-level context: this is the project's *current* document count,
    # not a claim that those documents were frozen as the run's input.
    input_document_scope: Literal["project"] = Field(
        default="project",
        description="input_document_count 是项目当前材料数（项目级上下文），不是本次运行固定的输入清单。",
    )


class TrustReportItem(BaseModel):
    id: UUID
    title: str
    status: str
    report_type: str
    citation_count: int = 0
    event_citations_mapped: int = 0
    has_generation_metrics: bool = False


class TrustBranchItem(BaseModel):
    id: UUID
    branch_name: str
    probability_score: float | None = None
    risk_score: float | None = None
    has_evidence_reference: bool = False


class TrustCheckItem(BaseModel):
    code: str
    label: str
    status: Literal["pass", "warn", "fail"]
    detail: str


class TrustGapItem(BaseModel):
    code: str
    severity: Literal["error", "warning", "info"]
    title: str
    detail: str


class TrustCompleteness(BaseModel):
    status: Literal["traced", "partial", "insufficient"]
    passed: int
    total: int
    label: str


class TrustSnapshot(BaseModel):
    schema_version: str = TRUST_SCHEMA_VERSION
    generated_at: datetime
    project_id: UUID
    run_id: UUID
    run: TrustRunInfo
    reproducibility: TrustReproducibility
    reports: list[TrustReportItem] = Field(default_factory=list)
    branches: list[TrustBranchItem] = Field(default_factory=list)
    event_count: int = 0
    timeline_event_ids: list[UUID] = Field(default_factory=list)
    checks: list[TrustCheckItem] = Field(default_factory=list)
    gaps: list[TrustGapItem] = Field(default_factory=list)
    completeness: TrustCompleteness
    disclaimer: str = TRUST_DISCLAIMER

    @field_serializer("generated_at", when_used="json")
    def _serialize_generated_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
