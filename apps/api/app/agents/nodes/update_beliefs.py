from __future__ import annotations


def update_beliefs(state: dict) -> dict:
    agent_context = state["agent_context"]
    beliefs = list(agent_context.get("beliefs", []))
    round_no = agent_context["observation"]["round_no"]
    memory_trace = agent_context.get("memory_trace", {})
    if round_no > 1:
        beliefs.append(f"round_{round_no}_situation_updated")
    if agent_context["observation"].get("intervention_hints"):
        beliefs.append("intervention_detected")
    if memory_trace.get("selected_action"):
        beliefs.append(f"last_action_was_{memory_trace['selected_action']}")
    if float(memory_trace.get("pressure_level", 0.15)) > 0.35:
        beliefs.append("pressure_is_increasing")
    if float(memory_trace.get("knowledge_score", 0.1)) > 0.2:
        beliefs.append("knowledge_scope_has_expanded")
    if len(agent_context["observation"].get("known_relations", [])) > 2:
        beliefs.append("relationship_context_is_getting_richer")
    if any(edge.get("type") in {"pressure_up", "conflict"} for edge in agent_context["observation"].get("known_relations", [])):
        beliefs.append("graph_indicates_rising_conflict")
    return {"belief_updates": {"beliefs": beliefs}}
