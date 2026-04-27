from __future__ import annotations


_CONTRADICTION_PAIRS: dict[str, str] = {
    "pressure_is_increasing": "pressure_is_decreasing",
    "pressure_is_decreasing": "pressure_is_increasing",
    "knowledge_scope_has_expanded": "knowledge_is_limited",
    "knowledge_is_limited": "knowledge_scope_has_expanded",
    "graph_indicates_rising_conflict": "graph_indicates_reducing_conflict",
    "graph_indicates_reducing_conflict": "graph_indicates_rising_conflict",
}

_ROUND_STALE_PREFIX = "round_"
_MAX_ROUNDED_SITUATION_BELIEFS = 5


def _remove_contradictions(beliefs: list[str], new_belief: str) -> list[str]:
    contradiction = _CONTRADICTION_PAIRS.get(new_belief)
    if contradiction:
        return [b for b in beliefs if b != contradiction]
    return beliefs


def _prune_stale_round_beliefs(beliefs: list[str]) -> list[str]:
    round_beliefs = [b for b in beliefs if b.startswith(_ROUND_STALE_PREFIX)]
    other_beliefs = [b for b in beliefs if not b.startswith(_ROUND_STALE_PREFIX)]
    if len(round_beliefs) <= _MAX_ROUNDED_SITUATION_BELIEFS:
        return beliefs
    round_beliefs.sort()
    kept = round_beliefs[-_MAX_ROUNDED_SITUATION_BELIEFS:]
    return other_beliefs + kept


def update_beliefs(state: dict) -> dict:
    agent_context = state["agent_context"]
    beliefs = list(agent_context.get("beliefs", []))
    round_no = agent_context["observation"]["round_no"]
    memory_trace = agent_context.get("memory_trace", {})

    new_beliefs_to_add: list[str] = []
    if round_no > 1:
        new_beliefs_to_add.append(f"round_{round_no}_situation_updated")
    if agent_context["observation"].get("intervention_hints"):
        new_beliefs_to_add.append("intervention_detected")
    if memory_trace.get("selected_action"):
        new_beliefs_to_add.append(f"last_action_was_{memory_trace['selected_action']}")
    if float(memory_trace.get("pressure_level", 0.15)) > 0.35:
        new_beliefs_to_add.append("pressure_is_increasing")
    else:
        new_beliefs_to_add.append("pressure_is_decreasing")
    if float(memory_trace.get("knowledge_score", 0.1)) > 0.2:
        new_beliefs_to_add.append("knowledge_scope_has_expanded")
    else:
        new_beliefs_to_add.append("knowledge_is_limited")
    if len(agent_context["observation"].get("known_relations", [])) > 2:
        new_beliefs_to_add.append("relationship_context_is_getting_richer")
    if any(edge.get("type") in {"pressure_up", "conflict"} for edge in agent_context["observation"].get("known_relations", [])):
        new_beliefs_to_add.append("graph_indicates_rising_conflict")
    else:
        new_beliefs_to_add.append("graph_indicates_reducing_conflict")

    for new_belief in new_beliefs_to_add:
        if new_belief not in beliefs:
            beliefs = _remove_contradictions(beliefs, new_belief)
            beliefs.append(new_belief)

    beliefs = _prune_stale_round_beliefs(beliefs)

    return {"belief_updates": {"beliefs": beliefs}}