from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field


class AgentInitRequest(BaseModel):
    provider: str | None = None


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


class AgentCreateRequest(BaseModel):
    entity_id: UUID
    role_type: str = Field(min_length=1, max_length=32)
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
    role_type: str | None = Field(default=None, min_length=1, max_length=32)
    status: str | None = None
    goals_json: list | None = None
    beliefs_json: list | None = None
    traits_json: list | None = None
    knowledge_scope_json: list | None = None
    relations_json: list | None = None
    action_space_json: list | None = None
    persona_json: dict | None = None
