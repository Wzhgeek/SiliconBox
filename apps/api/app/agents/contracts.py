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
    utterance: str | None = None
    information_share: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class CombinedDecisionOutput(BaseModel):
    candidate_actions: list[PlannedAction | str] = Field(default_factory=list, max_length=2)
    summary: str
    selected_action_type: str | None = None
    rationale: str | None = None
    priority_score: float | None = Field(default=None, ge=0, le=1)
    risk_score: float | None = Field(default=None, ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    utterance: str | None = None
    information_share: list[str] = Field(default_factory=list)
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


class ExtractedEntity(BaseModel):
    entity_type: str
    name: str
    summary: str | None = None
    description: str | None = None
    attrs_json: dict = Field(default_factory=dict)
    confidence_score: float | None = Field(default=None, ge=0, le=1)


class ExtractedRelationship(BaseModel):
    from_name: str
    to_name: str
    relation_type: str
    weight: float = Field(ge=0, le=1)
    attrs_json: dict = Field(default_factory=dict)


class ExtractedTimelineEvent(BaseModel):
    event_type: str
    title: str
    description: str | None = None
    happened_at_label: str | None = None
    importance_score: float | None = Field(default=None, ge=0, le=1)
    related_entity_names: list[str] = Field(default_factory=list)
    payload_json: dict = Field(default_factory=dict)


class ExtractionOutput(BaseModel):
    entities: list[ExtractedEntity] = Field(default_factory=list)
    relationships: list[ExtractedRelationship] = Field(default_factory=list)
    timeline_events: list[ExtractedTimelineEvent] = Field(default_factory=list)
    meta: dict = Field(default_factory=dict)


class ReportTurningPoint(BaseModel):
    round_no: int | None = None
    event_code: str | None = None
    title: str
    description: str | None = None


class ReportAgentAnalysisItem(BaseModel):
    agent_id: str
    summary: str
    selected_action_type: str | None = None
    rationale: str | None = None
    priority_score: float | None = Field(default=None, ge=0, le=1)
    risk_score: float | None = Field(default=None, ge=0, le=1)


class ReportRisksOutput(BaseModel):
    latest_risks: list[float] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ReportBuilderOutput(BaseModel):
    headline: str
    latest_round_summary: dict = Field(default_factory=dict)
    key_turning_points: list[ReportTurningPoint] = Field(default_factory=list)
    agent_analysis: list[ReportAgentAnalysisItem] = Field(default_factory=list)
    risks_uncertainties: ReportRisksOutput = Field(default_factory=ReportRisksOutput)


class ReportExecutiveOutput(BaseModel):
    headline: str
    summary: str = ""
    risk_notes: list[str] = Field(default_factory=list)
