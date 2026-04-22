from __future__ import annotations

from app.simulation.schemas import AgentContext
from app.simulation.schemas import Observation
from app.simulation.schemas import WorldStateSnapshot

MAX_VISIBLE_EVENTS = 3
MAX_KNOWN_ENTITIES = 5
MAX_KNOWN_RELATIONS = 6
MAX_GRAPH_NEIGHBORS = 5
MAX_RECENT_EVENT_TITLE_LENGTH = 80
MAX_RECENT_EVENT_DESC_LENGTH = 140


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
    trimmed_events = _trim_recent_events(recent_events)
    private_truth = _normalize_private_truth((agent.persona_json or {}).get("private_truth"))
    memory_trace = {
        "last_actions": list(previous_agent_state.get("last_actions", [])),
        "selected_action": previous_agent_state.get("selected_action"),
        "pressure_level": previous_agent_state.get("pressure_level", 0.15),
        "knowledge_score": previous_agent_state.get("knowledge_score", 0.1),
        "recent_event_titles": [event["title"][:MAX_RECENT_EVENT_TITLE_LENGTH] for event in trimmed_events[-3:]],
        "recent_event_descriptions": [event["description"][:MAX_RECENT_EVENT_DESC_LENGTH] for event in trimmed_events[-2:]],
        "graph_neighbor_count": len(graph_neighbors),
        "known_relation_count": len(known_relations),
        "private_truth_active": bool(private_truth.get("is_perpetrator") or private_truth.get("text")),
    }
    observation = Observation(
        round_no=world_state.round_no,
        visible_event_ids=[event["event_code"] for event in trimmed_events],
        visible_events=trimmed_events,
        known_entities=known_entities,
        known_relations=known_relations,
        graph_neighbors=graph_neighbors,
        local_metrics=_trim_metrics(world_state.metrics),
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
        persona={**dict(agent.persona_json or {}), "private_truth": private_truth},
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
    return [_trim_node(node_map[item_id]) for item_id in related_ids if item_id in node_map][:MAX_KNOWN_ENTITIES]


def _build_known_relations(graph_snapshot: dict, entity_id: str, fallback_relations: list[dict]) -> list[dict]:
    relations = [
        edge
        for edge in graph_snapshot.get("edges", [])
        if edge.get("source") == entity_id or edge.get("target") == entity_id
    ]
    source_relations = relations[:MAX_KNOWN_RELATIONS] if relations else list(fallback_relations or [])[:MAX_KNOWN_RELATIONS]
    return [_trim_edge(item) for item in source_relations]


def _build_graph_neighbors(graph_snapshot: dict, entity_id: str) -> list[dict]:
    node_map = {item.get("id"): item for item in graph_snapshot.get("nodes", []) if item.get("id")}
    neighbors: list[dict] = []
    for edge in graph_snapshot.get("edges", []):
        if edge.get("source") == entity_id and edge.get("target") in node_map:
            neighbors.append({"edge": edge, "node": node_map[edge["target"]]})
        elif edge.get("target") == entity_id and edge.get("source") in node_map:
            neighbors.append({"edge": edge, "node": node_map[edge["source"]]})
    return [
        {
            "edge": _trim_edge(item["edge"]),
            "node": _trim_node(item["node"]),
        }
        for item in neighbors[:MAX_GRAPH_NEIGHBORS]
    ]


def _trim_recent_events(recent_events: list[dict]) -> list[dict]:
    trimmed = []
    for event in recent_events[-MAX_VISIBLE_EVENTS:]:
        trimmed.append(
            {
                "event_code": event.get("event_code"),
                "title": (event.get("title") or "")[:MAX_RECENT_EVENT_TITLE_LENGTH],
                "description": (event.get("description") or "")[:MAX_RECENT_EVENT_DESC_LENGTH],
                "round_no": event.get("round_no"),
            }
        )
    return trimmed


def _trim_metrics(metrics: dict) -> dict:
    priority_keys = [
        "tension_level",
        "investigation_progress",
        "suspicion_score",
        "witness_cooperation",
        "attention_level",
        "public_sentiment",
        "exploration_mode",
        "stagnation_rounds",
        "active_agents",
        "scenario_type",
    ]
    return {key: metrics.get(key) for key in priority_keys if key in metrics}


def _trim_node(node: dict) -> dict:
    attrs = dict(node.get("attrs") or {})
    trimmed_attrs = {
        key: attrs.get(key)
        for key in ["entity_code", "summary", "source_type", "dynamic_state", "agent_state"]
        if key in attrs
    }
    if isinstance(trimmed_attrs.get("summary"), str):
        trimmed_attrs["summary"] = trimmed_attrs["summary"][:120]
    return {
        "id": node.get("id"),
        "label": node.get("label"),
        "type": node.get("type"),
        "attrs": trimmed_attrs,
    }


def _trim_edge(edge: dict) -> dict:
    attrs = dict(edge.get("attrs") or {})
    trimmed_attrs = {
        key: attrs.get(key)
        for key in ["source_type", "judge_status", "based_on_action", "decision_source", "action_type"]
        if key in attrs
    }
    return {
        "id": edge.get("id"),
        "source": edge.get("source"),
        "target": edge.get("target"),
        "type": edge.get("type"),
        "weight": edge.get("weight"),
        "attrs": trimmed_attrs,
    }


def _normalize_private_truth(value) -> dict:
    if isinstance(value, dict):
        return {
            **value,
            "text": str(value.get("text") or value.get("summary") or ""),
            "is_perpetrator": bool(value.get("is_perpetrator", False)),
        }
    if isinstance(value, str):
        return {"text": value, "is_perpetrator": True}
    return {"text": "", "is_perpetrator": False}
