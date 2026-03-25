from __future__ import annotations

from app.agents.context_builder import build_agent_context
from app.agents.graph_builder import build_agent_graph
from app.simulation.schemas import CandidateAction
from app.simulation.schemas import DecisionResult
from app.simulation.schemas import WorldStateSnapshot


class DecisionEngine:
    def __init__(self) -> None:
        self.agent_graph = build_agent_graph()

    def plan(
        self,
        *,
        agents: list,
        world_state: WorldStateSnapshot,
        recent_events: list[dict],
        intervention_context: dict | None = None,
        use_llm_plan: bool = False,
        use_llm_reflection: bool = False,
    ) -> list[DecisionResult]:
        results: list[DecisionResult] = []
        for agent in agents:
            context = build_agent_context(
                agent=agent,
                world_state=world_state,
                recent_events=recent_events,
                intervention_context=intervention_context,
            )
            graph_result = self.agent_graph.invoke(
                {
                    "agent_context": context.to_dict(),
                    "use_llm": use_llm_plan,
                    "use_llm_reflection": use_llm_reflection,
                },
                config={"configurable": {"thread_id": f"agent-{context.agent_id}-round-{world_state.round_no}"}},
            )
            actions = [
                CandidateAction(
                    actor_agent_id=item["actor_agent_id"],
                    actor_entity_id=item["actor_entity_id"],
                    action_type=item["action_type"],
                    decision_source=item.get("decision_source", "unknown"),
                    target_entity_id=item.get("target_entity_id"),
                    target_event_id=item.get("target_event_id"),
                    parameters=item.get("parameters") or {},
                    reason=item["reason"],
                    confidence=float(item.get("confidence", 0.0)),
                    llm_error=item.get("llm_error"),
                    preconditions=list(item.get("preconditions") or []),
                    expected_effects=list(item.get("expected_effects") or []),
                )
                for item in graph_result.get("candidate_actions", [])
            ]
            final_decision = graph_result.get("final_decision") or {}
            selected_action_type = final_decision.get("selected_action_type")
            priority_score = final_decision.get("priority_score")
            if selected_action_type:
                for action in actions:
                    if action.action_type == selected_action_type:
                        boost = float(priority_score or 0.1)
                        action.confidence = min(1.0, round(action.confidence + boost * 0.2, 2))
                        action.parameters = {**action.parameters, "selected_by_reflection": True}
            actions.sort(key=lambda item: item.confidence, reverse=True)
            plan_source_method = _map_provider_to_source_method((graph_result.get("llm_raw_plan") or {}).get("provider"))
            reflection_source_method = _map_provider_to_source_method((graph_result.get("llm_raw_reflection") or {}).get("provider"))
            results.append(
                DecisionResult(
                    agent_id=context.agent_id,
                    candidate_actions=actions,
                    observation_summary=dict(graph_result.get("observation_summary") or {}),
                    belief_updates=dict(graph_result.get("belief_updates") or {}),
                    decision_summary=final_decision.get("summary"),
                    decision_confidence=final_decision.get("confidence"),
                    selected_action_type=selected_action_type,
                    decision_rationale=final_decision.get("rationale"),
                    priority_score=priority_score,
                    risk_score=final_decision.get("risk_score"),
                    plan_source_method=plan_source_method,
                    reflection_source_method=reflection_source_method,
                    reflection_notes=list(graph_result.get("reflection_notes") or []),
                    llm_raw_plan=dict(graph_result.get("llm_raw_plan") or {}),
                    llm_raw_reflection=dict(graph_result.get("llm_raw_reflection") or {}),
                )
            )
        return results


def _map_provider_to_source_method(provider: str | None) -> str:
    if provider == "deepseek":
        return "real_llm"
    if provider in {"fallback", "none"}:
        return "template_fallback"
    if provider == "llm_disabled":
        return "llm_disabled"
    if provider == "not_used":
        return "not_used"
    return "template_fallback"
