from __future__ import annotations

from pydantic import BaseModel
from pydantic import Field


class PlannedAction(BaseModel):
    action_type: str
    target_entity_id: str | None = None
    target_event_id: str | None = None
    parameters: dict = Field(default_factory=dict)
    reason: str
    confidence: float = Field(ge=0, le=1)
    preconditions: list[str] = Field(default_factory=list)
    expected_effects: list[str] = Field(default_factory=list)


class PlanActionsOutput(BaseModel):
    candidate_actions: list[PlannedAction | str] = Field(default_factory=list, max_length=2)


class ReflectionOutput(BaseModel):
    summary: str
    selected_action_type: str | None = None
    rationale: str | None = None
    priority_score: float | None = Field(default=None, ge=0, le=1)
    risk_score: float | None = Field(default=None, ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    notes: list[str] = Field(default_factory=list)


class GraphJudgeNode(BaseModel):
    label: str
    node_type: str
    attrs: dict = Field(default_factory=dict)


class GraphJudgeEdge(BaseModel):
    source: str
    target: str
    edge_type: str
    weight: float = Field(ge=0, le=1)
    attrs: dict = Field(default_factory=dict)


class GraphJudgeOutput(BaseModel):
    new_nodes: list[GraphJudgeNode] = Field(default_factory=list)
    new_edges: list[GraphJudgeEdge] = Field(default_factory=list)
    updated_edges: list[GraphJudgeEdge] = Field(default_factory=list)
    rejected_updates: list[dict] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
