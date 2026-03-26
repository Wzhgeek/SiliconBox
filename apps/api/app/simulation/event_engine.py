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
        interaction_sessions: list | None = None,
        intervention_context: dict | None = None,
        rule_notes: list[str] | None = None,
    ) -> list[dict]:
        events: list[dict] = []
        agents_by_entity_id = {str(agent.entity_id): agent for agent in agents_by_id.values()}
        for index, action in enumerate(accepted_actions, start=1):
            agent = agents_by_id[action.actor_agent_id]
            decision_result = decision_results_by_agent.get(action.actor_agent_id)
            transcript = self._build_dialogue_transcript(
                actor=agent,
                action=action,
                decision_result=decision_result,
                agents_by_entity_id=agents_by_entity_id,
                decision_results_by_agent=decision_results_by_agent,
            )
            if decision_result is not None and not getattr(decision_result, "dialogue_transcript", None):
                decision_result.dialogue_transcript = list(transcript)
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
                utterance=getattr(decision_result, "utterance", None),
                information_share=list(getattr(decision_result, "information_share", []) or []),
                dialogue_transcript=transcript,
                reflection_notes=list(getattr(decision_result, "reflection_notes", []) or []),
                llm_raw_plan=dict(getattr(decision_result, "llm_raw_plan", {}) or {}),
                llm_raw_reflection=dict(getattr(decision_result, "llm_raw_reflection", {}) or {}),
                interaction_session_refs=self._match_session_refs(
                    actor_agent_id=str(agent.id),
                    target_entity_id=action.target_entity_id,
                    interaction_sessions=interaction_sessions or [],
                ),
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
                        transcript=transcript,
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
        transcript: list[dict],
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
        if transcript:
            dialogue_excerpt = " ".join(item.get("text", "") for item in transcript[:2] if item.get("text"))
            if dialogue_excerpt:
                parts.append(f"本轮对话：{dialogue_excerpt}")
        return " ".join(parts)

    def _build_dialogue_transcript(
        self,
        *,
        actor,
        action: CandidateAction,
        decision_result,
        agents_by_entity_id: dict[str, object],
        decision_results_by_agent: dict[str, object],
    ) -> list[dict]:
        if decision_result is None:
            return []
        transcript: list[dict] = []
        utterance = (getattr(decision_result, "utterance", None) or "").strip()
        information_share = [str(item).strip() for item in (getattr(decision_result, "information_share", []) or []) if str(item).strip()]
        target_agent = agents_by_entity_id.get(str(action.target_entity_id)) if action.target_entity_id else None
        source_method = getattr(decision_result, "reflection_source_method", "template_fallback")
        if utterance:
            transcript.append(
                {
                    "kind": "utterance",
                    "speaker_agent_id": str(actor.id),
                    "speaker_role": actor.role_type,
                    "listener_agent_id": str(getattr(target_agent, "id", "")) or None,
                    "listener_role": getattr(target_agent, "role_type", None),
                    "text": utterance,
                    "action_type": action.action_type,
                    "source_method": source_method,
                }
            )
        elif information_share:
            transcript.append(
                {
                    "kind": "utterance",
                    "speaker_agent_id": str(actor.id),
                    "speaker_role": actor.role_type,
                    "listener_agent_id": str(getattr(target_agent, "id", "")) or None,
                    "listener_role": getattr(target_agent, "role_type", None),
                    "text": f"{actor.role_type} 透露：{'；'.join(information_share[:2])}",
                    "action_type": action.action_type,
                    "source_method": "template_fallback",
                }
            )

        if target_agent is not None:
            target_result = decision_results_by_agent.get(str(target_agent.id))
            response_text = self._build_target_response(
                target_agent=target_agent,
                target_result=target_result,
                source_action=action.action_type,
            )
            if response_text:
                transcript.append(
                    {
                        "kind": "response",
                        "speaker_agent_id": str(target_agent.id),
                        "speaker_role": target_agent.role_type,
                        "listener_agent_id": str(actor.id),
                        "listener_role": actor.role_type,
                        "text": response_text,
                        "action_type": getattr(target_result, "selected_action_type", None),
                        "source_method": getattr(target_result, "reflection_source_method", "template_fallback")
                        if target_result is not None
                        else "template_fallback",
                    }
                )
        return transcript

    def _build_target_response(self, *, target_agent, target_result, source_action: str) -> str | None:
        if target_result is not None:
            utterance = (getattr(target_result, "utterance", None) or "").strip()
            if utterance:
                return utterance
            rationale = (getattr(target_result, "decision_rationale", None) or "").strip()
            if rationale:
                return f"{target_agent.role_type} 回应：{rationale}"
        mapping = {
            "question": f"{target_agent.role_type} 短暂停顿后表示会谨慎回应。",
            "collect": f"{target_agent.role_type} 对线索搜集表现出明显警惕。",
            "verify": f"{target_agent.role_type} 试图重新解释先前的信息。",
            "speak": f"{target_agent.role_type} 接住话题并补充了片段信息。",
            "hide": f"{target_agent.role_type} 明显回避了关键细节。",
        }
        return mapping.get(source_action)

    def _match_session_refs(self, *, actor_agent_id: str, target_entity_id: str | None, interaction_sessions: list) -> list[str]:
        matched: list[str] = []
        for item in interaction_sessions:
            participant_ids = set(item.participant_agent_ids if hasattr(item, "participant_agent_ids") else item.get("participant_agent_ids", []))
            if actor_agent_id in participant_ids:
                matched.append(item.session_id if hasattr(item, "session_id") else item.get("session_id"))
        return [item for item in matched if item]
