from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class SimulationRunConfig:
    scenario_type: str
    max_rounds: int
    run_name: str
    llm_mode: str = "balanced"
    use_llm_plan: bool = False
    use_llm_reflection: bool = False
    use_llm_graph_judge: bool = False
    branching_enabled: bool = True
    branch_threshold: float = 0.7
    save_every_round: bool = True
    based_on_branch_id: str | None = None
    intervention_context: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class WorldStateSnapshot:
    round_no: int
    agent_states: list[dict[str, Any]] = field(default_factory=list)
    entity_states: list[dict[str, Any]] = field(default_factory=list)
    relationship_deltas: list[dict[str, Any]] = field(default_factory=list)
    graph_snapshot: dict[str, Any] = field(default_factory=dict)
    interaction_sessions: list[dict[str, Any]] = field(default_factory=list)
    agent_cognition_logs: list[dict[str, Any]] = field(default_factory=list)
    active_variables: list[dict[str, Any]] = field(default_factory=list)
    recent_event_ids: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    branch_source: str | None = None
    evidence_map: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "round_no": self.round_no,
            "agent_states": self.agent_states,
            "entity_states": self.entity_states,
            "relationship_deltas": self.relationship_deltas,
            "graph_snapshot": self.graph_snapshot,
            "interaction_sessions": self.interaction_sessions,
            "agent_cognition_logs": self.agent_cognition_logs,
            "active_variables": self.active_variables,
            "recent_event_ids": self.recent_event_ids,
            "metrics": self.metrics,
            "branch_source": self.branch_source,
            "evidence_map": self.evidence_map,
        }


@dataclass(slots=True)
class Observation:
    round_no: int
    visible_event_ids: list[str] = field(default_factory=list)
    visible_events: list[dict[str, Any]] = field(default_factory=list)
    known_entities: list[dict[str, Any]] = field(default_factory=list)
    known_relations: list[dict[str, Any]] = field(default_factory=list)
    graph_neighbors: list[dict[str, Any]] = field(default_factory=list)
    local_metrics: dict[str, Any] = field(default_factory=dict)
    intervention_hints: list[dict[str, Any]] = field(default_factory=list)
    evidence_map: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "round_no": self.round_no,
            "visible_event_ids": self.visible_event_ids,
            "visible_events": self.visible_events,
            "known_entities": self.known_entities,
            "known_relations": self.known_relations,
            "graph_neighbors": self.graph_neighbors,
            "local_metrics": self.local_metrics,
            "intervention_hints": self.intervention_hints,
            "evidence_map": self.evidence_map,
        }


@dataclass(slots=True)
class AgentContext:
    agent_id: str
    entity_id: str
    role_type: str
    goals: list[str]
    beliefs: list[str]
    traits: list[str]
    knowledge_scope: list[str]
    relations: list[dict[str, Any]]
    action_space: list[str]
    persona: dict[str, Any]
    memory_trace: dict[str, Any]
    observation: Observation

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "entity_id": self.entity_id,
            "role_type": self.role_type,
            "goals": self.goals,
            "beliefs": self.beliefs,
            "traits": self.traits,
            "knowledge_scope": self.knowledge_scope,
            "relations": self.relations,
            "action_space": self.action_space,
            "persona": self.persona,
            "memory_trace": self.memory_trace,
            "observation": self.observation.to_dict(),
        }


@dataclass(slots=True)
class CandidateAction:
    actor_agent_id: str
    actor_entity_id: str
    action_type: str
    decision_source: str
    target_entity_id: str | None
    target_event_id: str | None
    parameters: dict[str, Any]
    reason: str
    confidence: float
    llm_error: str | None = None
    preconditions: list[str] = field(default_factory=list)
    expected_effects: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "actor_agent_id": self.actor_agent_id,
            "actor_entity_id": self.actor_entity_id,
            "action_type": self.action_type,
            "decision_source": self.decision_source,
            "target_entity_id": self.target_entity_id,
            "target_event_id": self.target_event_id,
            "parameters": self.parameters,
            "reason": self.reason,
            "confidence": self.confidence,
            "llm_error": self.llm_error,
            "preconditions": self.preconditions,
            "expected_effects": self.expected_effects,
        }


@dataclass(slots=True)
class DecisionResult:
    agent_id: str
    candidate_actions: list[CandidateAction]
    observation_summary: dict[str, Any] = field(default_factory=dict)
    belief_updates: dict[str, Any] = field(default_factory=dict)
    decision_summary: str | None = None
    decision_confidence: float | None = None
    selected_action_type: str | None = None
    decision_rationale: str | None = None
    priority_score: float | None = None
    risk_score: float | None = None
    plan_source_method: str = "template_fallback"
    reflection_source_method: str = "template_fallback"
    utterance: str | None = None
    information_share: list[str] = field(default_factory=list)
    dialogue_transcript: list[dict[str, Any]] = field(default_factory=list)
    interaction_session_refs: list[str] = field(default_factory=list)
    reflection_notes: list[str] = field(default_factory=list)
    llm_raw_plan: dict[str, Any] = field(default_factory=dict)
    llm_raw_reflection: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RuleCheckResult:
    accepted_actions: list[CandidateAction]
    rejected_actions: list[dict[str, Any]]
    conflict_notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class TimelineEventPayload:
    source_method: str
    actor_role: str
    action_type: str
    decision_source: str
    plan_source_method: str = "template_fallback"
    reflection_source_method: str = "template_fallback"
    llm_error: str | None = None
    decision_summary: str | None = None
    decision_rationale: str | None = None
    selected_action_type: str | None = None
    priority_score: float | None = None
    risk_score: float | None = None
    utterance: str | None = None
    information_share: list[str] = field(default_factory=list)
    dialogue_transcript: list[dict[str, Any]] = field(default_factory=list)
    interaction_session_refs: list[str] = field(default_factory=list)
    reflection_notes: list[str] = field(default_factory=list)
    llm_raw_plan: dict[str, Any] = field(default_factory=dict)
    llm_raw_reflection: dict[str, Any] = field(default_factory=dict)
    intervention_context: dict[str, Any] = field(default_factory=dict)
    rule_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_method": self.source_method,
            "actor_role": self.actor_role,
            "action_type": self.action_type,
            "decision_source": self.decision_source,
            "plan_source_method": self.plan_source_method,
            "reflection_source_method": self.reflection_source_method,
            "llm_error": self.llm_error,
            "decision_summary": self.decision_summary,
            "decision_rationale": self.decision_rationale,
            "selected_action_type": self.selected_action_type,
            "priority_score": self.priority_score,
            "risk_score": self.risk_score,
            "utterance": self.utterance,
            "information_share": self.information_share,
            "dialogue_transcript": self.dialogue_transcript,
            "interaction_session_refs": self.interaction_session_refs,
            "reflection_notes": self.reflection_notes,
            "llm_raw_plan": self.llm_raw_plan,
            "llm_raw_reflection": self.llm_raw_reflection,
            "intervention_context": self.intervention_context,
            "rule_notes": self.rule_notes,
        }


@dataclass(slots=True)
class BranchCandidate:
    branch_name: str
    trigger_type: str
    trigger_reason: str
    probability_score: float | None = None
    risk_score: float | None = None
    branch_summary: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class BranchEvaluationResult:
    should_branch: bool
    branches: list[BranchCandidate] = field(default_factory=list)


@dataclass(slots=True)
class GraphNodeProposal:
    node_id: str
    label: str
    node_type: str
    attrs: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GraphEdgeProposal:
    edge_id: str
    source: str
    target: str
    edge_type: str
    weight: float | None = None
    attrs: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GraphJudgeResult:
    source_method: str = "rule_graph_judge"
    new_nodes: list[GraphNodeProposal] = field(default_factory=list)
    new_edges: list[GraphEdgeProposal] = field(default_factory=list)
    updated_edges: list[GraphEdgeProposal] = field(default_factory=list)
    rejected_updates: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class InteractionTurn:
    turn_index: int
    speaker_agent_id: str
    speaker_role: str
    audience_agent_ids: list[str] = field(default_factory=list)
    text: str = ""
    intent: str = "inform"
    shared_information: list[str] = field(default_factory=list)
    hidden_intent: str | None = None
    visibility: str = "session"

    def to_dict(self) -> dict[str, Any]:
        return {
            "turn_index": self.turn_index,
            "speaker_agent_id": self.speaker_agent_id,
            "speaker_role": self.speaker_role,
            "audience_agent_ids": self.audience_agent_ids,
            "text": self.text,
            "intent": self.intent,
            "shared_information": self.shared_information,
            "hidden_intent": self.hidden_intent,
            "visibility": self.visibility,
        }


@dataclass(slots=True)
class InteractionSession:
    session_id: str
    round_no: int
    session_type: str
    topic: str
    visibility: str
    starter_agent_id: str | None
    participant_agent_ids: list[str] = field(default_factory=list)
    participant_roles: list[str] = field(default_factory=list)
    turns: list[InteractionTurn] = field(default_factory=list)
    outcome: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "round_no": self.round_no,
            "session_type": self.session_type,
            "topic": self.topic,
            "visibility": self.visibility,
            "starter_agent_id": self.starter_agent_id,
            "participant_agent_ids": self.participant_agent_ids,
            "participant_roles": self.participant_roles,
            "turns": [item.to_dict() for item in self.turns],
            "outcome": self.outcome,
        }


@dataclass(slots=True)
class SimulationStepResult:
    round_no: int
    decision_results: list[DecisionResult]
    accepted_actions: list[CandidateAction]
    interaction_sessions: list[InteractionSession]
    events: list[dict[str, Any]]
    next_state: WorldStateSnapshot
    graph_updates: GraphJudgeResult | None = None
    branches: list[BranchCandidate] = field(default_factory=list)
