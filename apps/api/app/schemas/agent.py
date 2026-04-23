from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field


class AgentInitRequest(BaseModel):
    provider: str | None = None
    mode: str | None = "balanced"
    max_agents: int | None = Field(default=None, ge=1, le=64)


class AgentInitResponse(BaseModel):
    agent_count: int
    provider: str
    roles: list[str]


class AgentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    entity_id: UUID
    role_type: str
    status: str
    goals_json: list
    beliefs_json: list
    traits_json: list
    knowledge_scope_json: list
    relations_json: list
    action_space_json: list
    persona_json: dict
    init_source: str
    created_at: datetime
    updated_at: datetime


class AgentTrajectoryPoint(BaseModel):
    round_no: int
    selected_action: str | None = None
    last_actions: list[str] = Field(default_factory=list)
    pressure_level: float | None = None
    knowledge_score: float | None = None
    visible_event_titles: list[str] = Field(default_factory=list)
    belief_hints: list[str] = Field(default_factory=list)


class AgentDetailResponse(BaseModel):
    agent: AgentItem
    entity_name: str | None = None
    latest_state: dict = Field(default_factory=dict)
    memory_view: dict = Field(default_factory=dict)
    beliefs_view: dict = Field(default_factory=dict)
    trajectory: list[AgentTrajectoryPoint] = Field(default_factory=list)


class AgentMemoryResponse(BaseModel):
    agent_id: UUID
    entity_name: str | None = None
    memory_view: dict = Field(default_factory=dict)
    beliefs_view: dict = Field(default_factory=dict)
    latest_state: dict = Field(default_factory=dict)


class AgentSessionRound(BaseModel):
    round_no: int
    session_key: str | None = None
    observation_summary: dict = Field(default_factory=dict)
    belief_updates: dict = Field(default_factory=dict)
    candidate_actions: list[dict] = Field(default_factory=list)
    final_decision: dict = Field(default_factory=dict)
    dialogue_transcript: list[dict] = Field(default_factory=list)
    reflection_notes: list[str] = Field(default_factory=list)
    llm_raw_plan: dict = Field(default_factory=dict)
    llm_raw_reflection: dict = Field(default_factory=dict)


class AgentSessionsResponse(BaseModel):
    agent_id: UUID
    entity_name: str | None = None
    rounds: list[AgentSessionRound] = Field(default_factory=list)


class AgentInteractionsResponse(BaseModel):
    run_id: UUID
    interaction_matrix: list[dict] = Field(default_factory=list)
    influence_edges: list[dict] = Field(default_factory=list)
    agent_compare: list[dict] = Field(default_factory=list)


class AgentCreateRequest(BaseModel):
    entity_id: UUID
    role_type: str = Field(min_length=1, max_length=64)
    status: str = "active"
    goals_json: list = Field(default_factory=list)
    beliefs_json: list = Field(default_factory=list)
    traits_json: list = Field(default_factory=list)
    knowledge_scope_json: list = Field(default_factory=list)
    relations_json: list = Field(default_factory=list)
    action_space_json: list = Field(default_factory=list)
    persona_json: dict = Field(default_factory=dict)
    init_source: str = "manual"


class AgentUpdateRequest(BaseModel):
    role_type: str | None = Field(default=None, min_length=1, max_length=64)
    status: str | None = None
    goals_json: list | None = None
    beliefs_json: list | None = None
    traits_json: list | None = None
    knowledge_scope_json: list | None = None
    relations_json: list | None = None
    action_space_json: list | None = None
    persona_json: dict | None = None
