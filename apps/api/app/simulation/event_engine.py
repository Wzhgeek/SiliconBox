from __future__ import annotations

from app.simulation.schemas import CandidateAction
from app.simulation.schemas import TimelineEventPayload


class EventEngine:
    def generate_events(
        self,
        *,
        scenario_type: str,
        accepted_actions: list[CandidateAction],
        decision_results_by_agent: dict[str, object],
        round_no: int,
        agents_by_id: dict[str, object],
        intervention_context: dict | None = None,
        rule_notes: list[str] | None = None,
    ) -> list[dict]:
        events: list[dict] = []
        for index, action in enumerate(accepted_actions, start=1):
            agent = agents_by_id[action.actor_agent_id]
            decision_result = decision_results_by_agent.get(action.actor_agent_id)
            payload = TimelineEventPayload(
                source_method="engine_v1",
                actor_role=agent.role_type,
                action_type=action.action_type,
                decision_source=action.decision_source,
                plan_source_method=getattr(decision_result, "plan_source_method", "template_fallback"),
                reflection_source_method=getattr(decision_result, "reflection_source_method", "template_fallback"),
                llm_error=action.llm_error,
                decision_summary=getattr(decision_result, "decision_summary", None),
                decision_rationale=getattr(decision_result, "decision_rationale", None),
                selected_action_type=getattr(decision_result, "selected_action_type", None),
                priority_score=getattr(decision_result, "priority_score", None),
                risk_score=getattr(decision_result, "risk_score", None),
                reflection_notes=list(getattr(decision_result, "reflection_notes", []) or []),
                llm_raw_plan=dict(getattr(decision_result, "llm_raw_plan", {}) or {}),
                llm_raw_reflection=dict(getattr(decision_result, "llm_raw_reflection", {}) or {}),
                intervention_context=intervention_context or {},
                rule_notes=rule_notes or [],
            )
            events.append(
                {
                    "event_code_suffix": f"{round_no:02d}_{index:02d}",
                    "event_type": "simulated",
                    "title": self._build_title(scenario_type, agent.role_type, action.action_type, round_no),
                    "description": self._build_description(
                        role_type=agent.role_type,
                        action_type=action.action_type,
                        reason=action.reason,
                        decision_summary=getattr(decision_result, "decision_summary", None),
                        decision_rationale=getattr(decision_result, "decision_rationale", None),
                        priority_score=getattr(decision_result, "priority_score", None),
                        risk_score=getattr(decision_result, "risk_score", None),
                    ),
                    "round_no": round_no,
                    "importance_score": round(min(0.95, max(0.55, action.confidence)), 2),
                    "related_entity_ids": [action.actor_entity_id],
                    "payload_json": payload.to_dict(),
                }
            )
        return events

    def _build_title(self, scenario_type: str, role_type: str, action_type: str, round_no: int) -> str:
        if scenario_type == "social_opinion":
            return f"{role_type} 发起 {action_type} 第{round_no}轮"
        return f"{role_type} 执行 {action_type} 第{round_no}轮"

    def _build_description(
        self,
        *,
        role_type: str,
        action_type: str,
        reason: str,
        decision_summary: str | None,
        decision_rationale: str | None,
        priority_score: float | None,
        risk_score: float | None,
    ) -> str:
        parts = [f"{role_type} 采取 `{action_type}` 动作。"]
        if decision_summary:
            parts.append(f"决策总结：{decision_summary}。")
        if decision_rationale:
            parts.append(f"决策理由：{decision_rationale}。")
        else:
            parts.append(f"原因：{reason}")
        if priority_score is not None:
            parts.append(f"优先级评分：{priority_score:.2f}。")
        if risk_score is not None:
            parts.append(f"风险评分：{risk_score:.2f}。")
        return " ".join(parts)
