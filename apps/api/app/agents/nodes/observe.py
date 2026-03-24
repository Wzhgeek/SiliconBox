from __future__ import annotations


def observe(state: dict) -> dict:
    agent_context = state["agent_context"]
    observation = agent_context["observation"]
    memory_trace = agent_context.get("memory_trace", {})
    summary = {
        "round_no": observation["round_no"],
        "visible_event_count": len(observation.get("visible_event_ids", [])),
        "known_entity_count": len(observation.get("known_entities", [])),
        "known_relation_count": len(observation.get("known_relations", [])),
        "graph_neighbor_count": len(observation.get("graph_neighbors", [])),
        "active_metrics": observation.get("local_metrics", {}),
        "intervention_active": bool(observation.get("intervention_hints")),
        "recent_action_memory": memory_trace.get("last_actions", []),
        "pressure_level": memory_trace.get("pressure_level", 0.15),
    }
    return {"observation_summary": summary}
