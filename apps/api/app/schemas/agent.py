from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict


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

