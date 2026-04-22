from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field

from app.schemas.extraction import TimelineEventItem


class SimulationCreateRequest(BaseModel):
    run_name: str | None = None
    max_rounds: int = Field(default=3, ge=1, le=10)
    provider: str | None = "llm"
    mode: str | None = "balanced"


class SimulationCreateResponse(BaseModel):
    run_id: UUID
    status: str
    current_round: int
    total_events: int
    provider: str | None = None
    elapsed_ms: int | None = None


class WorldStateItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    run_id: UUID
    branch_id: UUID | None = None
    round_no: int
    snapshot_json: dict
    state_hash: str | None = None
    is_checkpoint: bool
    created_at: datetime


class SimulationRunItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    parent_run_id: UUID | None = None
    based_on_branch_id: UUID | None = None
    run_name: str
    scenario_type: str
    status: str
    max_rounds: int
    current_round: int
    stop_reason: str | None = None
    config_json: dict
    summary_json: dict
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class SimulationDetailResponse(BaseModel):
    run: SimulationRunItem
    states: list[WorldStateItem]
    events: list[TimelineEventItem]
    scenario: dict | None = None
    round_summaries: list[dict] = Field(default_factory=list)


class SimulationRoundItem(BaseModel):
    round_no: int
    state: WorldStateItem | None = None
    events: list[TimelineEventItem]


class SimulationRoundDetailResponse(BaseModel):
    run: SimulationRunItem
    round: SimulationRoundItem
    summary: dict | None = None


class SimulationRoundsResponse(BaseModel):
    run: SimulationRunItem
    rounds: list[SimulationRoundItem]
    round_summaries: list[dict] = Field(default_factory=list)


class SimulationRunUpdateRequest(BaseModel):
    run_name: str | None = Field(default=None, min_length=1, max_length=255)
