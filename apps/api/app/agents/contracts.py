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


class GraphOnlyExtractionOutput(BaseModel):
    """仅实体+关系，供与独立时间线 LLM 并行。"""
    entities: list[ExtractedEntity] = Field(default_factory=list)
    relationships: list[ExtractedRelationship] = Field(default_factory=list)
    meta: dict = Field(default_factory=dict)


class TimelineOnlyExtractionOutput(BaseModel):
    """独立时间线子任务输出（单独路由/模型）。"""
    timeline_events: list[ExtractedTimelineEvent] = Field(default_factory=list)
    meta: dict = Field(default_factory=dict)


class AgentInitPersonaBlock(BaseModel):
    role_type: str = Field(min_length=1, max_length=32)
    role_directive: str = ""
    goals: list[str] = Field(default_factory=list, max_length=24)
    beliefs: list[str] = Field(default_factory=list, max_length=24)
    traits: list[str] = Field(default_factory=list, max_length=16)
    actions: list[str] = Field(default_factory=list, max_length=16)
    is_primary_perpetrator: bool = False
    hidden_facts: list[str] = Field(default_factory=list, max_length=12)
    narrative_summary: str | None = None


class AgentInitItem(BaseModel):
    entity_id: str = Field(min_length=1)
    persona: AgentInitPersonaBlock


class AgentInitializationLLMOutput(BaseModel):
    agents: list[AgentInitItem] = Field(default_factory=list, max_length=64)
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


class ReportRoundOverviewItem(BaseModel):
    round_no: int
    summary: str
    information_gain_summary: str = ""
    notable_interactions: list[str] = Field(default_factory=list, max_length=4)


class ReportRoundOverviewOutput(BaseModel):
    overall_pattern: str = ""
    rounds: list[ReportRoundOverviewItem] = Field(default_factory=list, max_length=8)


class ReportTurningPointItem(BaseModel):
    round_no: int | None = None
    event_code: str | None = None
    title: str
    description: str = ""
    significance: str = ""


class ReportTurningPointsOutput(BaseModel):
    turning_points: list[ReportTurningPointItem] = Field(default_factory=list, max_length=6)


class ReportAgentAnalysisSectionItem(BaseModel):
    agent_id: str
    display_name: str | None = None
    role_type: str | None = None
    summary: str
    motivation: str = ""
    influence: str = ""
    selected_action_type: str | None = None
    risk_note: str = ""


class ReportAgentAnalysisOutput(BaseModel):
    agents: list[ReportAgentAnalysisSectionItem] = Field(default_factory=list, max_length=10)


class ReportGraphEvolutionOutput(BaseModel):
    summary: str
    node_change_summary: str = ""
    edge_change_summary: str = ""
    key_patterns: list[str] = Field(default_factory=list, max_length=6)


class ReportInteractionSessionItem(BaseModel):
    round_no: int | None = None
    session_type: str | None = None
    summary: str
    implications: str = ""


class ReportInteractionAnalysisOutput(BaseModel):
    summary: str
    notable_sessions: list[ReportInteractionSessionItem] = Field(default_factory=list, max_length=8)


class ReportInterventionBranchOutput(BaseModel):
    summary: str
    implications: list[str] = Field(default_factory=list, max_length=6)


class ReportRisksSectionOutput(BaseModel):
    top_risks: list[str] = Field(default_factory=list, max_length=6)
    uncertainties: list[str] = Field(default_factory=list, max_length=6)
    next_questions: list[str] = Field(default_factory=list, max_length=6)
