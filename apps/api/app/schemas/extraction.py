from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field


class ExtractRequest(BaseModel):
    document_ids: list[UUID] | None = None
    provider: str | None = None
    mode: str | None = "balanced"
    max_entities: int = Field(default=20, ge=1, le=500, description="写入库中的实体数量上限")
    max_relationships: int = Field(default=20, ge=1, le=2000, description="写入库中的关系数量上限")
    max_timeline_events: int = Field(default=20, ge=0, le=500, description="时间线事件数量上限，0 表示不写时间线")


class ExtractResponse(BaseModel):
    job_id: UUID
    status: str
    provider: str
    entity_count: int
    relationship_count: int
    timeline_event_count: int


class EntityItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    entity_code: str
    entity_type: str
    name: str
    summary: str | None = None
    description: str | None = None
    attrs_json: dict
    confidence_score: float | None = None
    source_document_ids: list
    created_at: datetime
    updated_at: datetime


class GraphNode(BaseModel):
    id: str
    label: str
    type: str
    attrs: dict[str, Any]


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    type: str
    weight: float | None = None
    attrs: dict[str, Any] = Field(default_factory=dict)


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    stats: dict[str, int]
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphNodeCreateRequest(BaseModel):
    id: str | None = None
    label: str
    type: str
    attrs: dict[str, Any] = Field(default_factory=dict)


class GraphNodeUpdateRequest(BaseModel):
    label: str | None = None
    type: str | None = None
    attrs: dict[str, Any] | None = None


class GraphEdgeCreateRequest(BaseModel):
    id: str | None = None
    source: str
    target: str
    type: str
    weight: float | None = None
    attrs: dict[str, Any] = Field(default_factory=dict)


class GraphEdgeUpdateRequest(BaseModel):
    type: str | None = None
    weight: float | None = None
    attrs: dict[str, Any] | None = None


class TimelineEventItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    run_id: UUID | None = None
    branch_id: UUID | None = None
    event_code: str
    event_type: str
    title: str
    description: str | None = None
    happened_at_label: str | None = None
    happened_at_ts: datetime | None = None
    round_no: int | None = None
    importance_score: float | None = None
    cause_event_ids: list
    related_entity_ids: list
    payload_json: dict
    created_at: datetime
