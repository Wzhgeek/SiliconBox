from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict


class InterventionCreateRequest(BaseModel):
    run_id: UUID
    target_round_no: int | None = None
    intervention_type: str
    title: str
    raw_input: str


class InterventionCreateResponse(BaseModel):
    intervention_id: UUID
    status: str


class InterventionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    run_id: UUID | None = None
    branch_id: UUID | None = None
    target_round_no: int | None = None
    intervention_type: str
    title: str
    raw_input: str
    normalized_json: dict
    impact_scope_json: dict
    status: str
    created_at: datetime
    applied_at: datetime | None = None


class InterventionApplyRequest(BaseModel):
    new_run_name: str | None = None
    max_rounds: int | None = 3


class InterventionApplyResponse(BaseModel):
    branch_id: UUID
    run_id: UUID
    status: str


class BranchItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    run_id: UUID
    parent_branch_id: UUID | None = None
    source_state_id: UUID | None = None
    branch_name: str
    trigger_type: str
    trigger_round_no: int
    trigger_reason: str | None = None
    probability_score: float | None = None
    risk_score: float | None = None
    branch_status: str
    branch_summary: dict
    created_at: datetime
