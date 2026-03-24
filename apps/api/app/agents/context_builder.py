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
    graph_snapshot = world_state.graph_snapshot or {"nodes": [], "edges": []}
    previous_agent_state = next(
        (item for item in world_state.agent_states if item.get("agent_id") == str(agent.id)),
        {},
    )
    known_entities = _build_known_entities(graph_snapshot, str(agent.entity_id))
    known_relations = _build_known_relations(graph_snapshot, str(agent.entity_id), agent.relations_json or [])
    graph_neighbors = _build_graph_neighbors(graph_snapshot, str(agent.entity_id))
    memory_trace = {
        "last_actions": list(previous_agent_state.get("last_actions", [])),
        "selected_action": previous_agent_state.get("selected_action"),
        "pressure_level": previous_agent_state.get("pressure_level", 0.15),
        "knowledge_score": previous_agent_state.get("knowledge_score", 0.1),
        "recent_event_titles": [event["title"] for event in recent_events[-3:]],
        "recent_event_descriptions": [event["description"] for event in recent_events[-2:]],
        "graph_neighbor_count": len(graph_neighbors),
        "known_relation_count": len(known_relations),
    }
    observation = Observation(
        round_no=world_state.round_no,
        visible_event_ids=[event["event_code"] for event in recent_events],
        visible_events=recent_events,
        known_entities=known_entities,
        known_relations=known_relations,
        graph_neighbors=graph_neighbors,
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


def _build_known_entities(graph_snapshot: dict, entity_id: str) -> list[dict]:
    node_map = {item.get("id"): item for item in graph_snapshot.get("nodes", []) if item.get("id")}
    related_ids = {entity_id}
    for edge in graph_snapshot.get("edges", []):
        if edge.get("source") == entity_id and edge.get("target"):
            related_ids.add(edge["target"])
        if edge.get("target") == entity_id and edge.get("source"):
            related_ids.add(edge["source"])
    return [node_map[item_id] for item_id in related_ids if item_id in node_map][:8]


def _build_known_relations(graph_snapshot: dict, entity_id: str, fallback_relations: list[dict]) -> list[dict]:
    relations = [
        edge
        for edge in graph_snapshot.get("edges", [])
        if edge.get("source") == entity_id or edge.get("target") == entity_id
    ]
    return relations[:10] if relations else list(fallback_relations or [])


def _build_graph_neighbors(graph_snapshot: dict, entity_id: str) -> list[dict]:
    node_map = {item.get("id"): item for item in graph_snapshot.get("nodes", []) if item.get("id")}
    neighbors: list[dict] = []
    for edge in graph_snapshot.get("edges", []):
        if edge.get("source") == entity_id and edge.get("target") in node_map:
            neighbors.append({"edge": edge, "node": node_map[edge["target"]]})
        elif edge.get("target") == entity_id and edge.get("source") in node_map:
            neighbors.append({"edge": edge, "node": node_map[edge["source"]]})
    return neighbors[:8]
