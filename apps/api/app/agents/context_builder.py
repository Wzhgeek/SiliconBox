from __future__ import annotations

from app.simulation.schemas import AgentContext
from app.simulation.schemas import Observation
from app.simulation.schemas import WorldStateSnapshot


def build_agent_context(
    *,
    agent,
    world_state: WorldStateSnapshot,
    recent_events: list[dict],
    intervention_context: dict | None = None,
) -> AgentContext:
    previous_agent_state = next(
        (item for item in world_state.agent_states if item.get("agent_id") == str(agent.id)),
        {},
    )
    memory_trace = {
        "last_actions": list(previous_agent_state.get("last_actions", [])),
        "selected_action": previous_agent_state.get("selected_action"),
        "pressure_level": previous_agent_state.get("pressure_level", 0.15),
        "knowledge_score": previous_agent_state.get("knowledge_score", 0.1),
        "recent_event_titles": [event["title"] for event in recent_events[-3:]],
        "recent_event_descriptions": [event["description"] for event in recent_events[-2:]],
    }
    observation = Observation(
        round_no=world_state.round_no,
        visible_event_ids=[event["event_code"] for event in recent_events],
        visible_events=recent_events,
        known_entities=[],
        known_relations=agent.relations_json or [],
        local_metrics=world_state.metrics,
        intervention_hints=[intervention_context] if intervention_context else [],
    )
    return AgentContext(
        agent_id=str(agent.id),
        entity_id=str(agent.entity_id),
        role_type=agent.role_type,
        goals=list(agent.goals_json or []),
        beliefs=list(agent.beliefs_json or []),
        traits=list(agent.traits_json or []),
        knowledge_scope=list(agent.knowledge_scope_json or []),
        relations=list(agent.relations_json or []),
        action_space=list(agent.action_space_json or []),
        persona=dict(agent.persona_json or {}),
        memory_trace=memory_trace,
        observation=observation,
    )
