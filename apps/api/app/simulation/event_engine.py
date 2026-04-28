from __future__ import annotations

from app.simulation.scenario_adapters import get_scenario_adapter
from app.simulation.schemas import CandidateAction
from app.simulation.schemas import TimelineEventPayload


def _simulation_event_title(
    *,
    agent,
    action: CandidateAction,
    decision_result,
) -> str:
    """优先用自然语言 utterance/summary/reason 作为事件标题，避免“角色 执行 action 第N轮”的机械标题。"""
    if decision_result is not None:
        utterance = (getattr(decision_result, "utterance", None) or "").strip()
        if utterance:
            line = utterance.replace("\n", " ").strip()
            return line[:80] + ("…" if len(line) > 80 else "")
        summary = (getattr(decision_result, "decision_summary", None) or "").strip()
        if summary:
            line = summary.replace("\n", " ").strip()
            return line[:80] + ("…" if len(line) > 80 else "")
    reason = (action.reason or "").strip()
    if reason and len(reason) > 8:
        line = reason.replace("\n", " ").strip()
        return line[:80] + ("…" if len(line) > 80 else "")
    persona = getattr(agent, "persona_json", None) or {}
    display = ""
    if isinstance(persona, dict):
        display = str(persona.get("display_name") or persona.get("name") or "").strip()
    actor_label = display or getattr(agent, "role_type", "agent")
    return f"{actor_label}：为应对局势采取「{action.action_type}」"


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
        adapter = get_scenario_adapter(scenario_type)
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
                    "title": _simulation_event_title(
                        agent=agent,
                        action=action,
                        decision_result=decision_result,
                    ),
                    "description": adapter.event_description(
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
            "cross_examine": f"{target_agent.role_type} 在追问之下显得有些局促。",
            "surveil": f"{target_agent.role_type} 察觉到被观察，表现得更克制。",
            "clarify": f"{target_agent.role_type} 表示愿意进一步说明情况。",
            "corroborate": f"{target_agent.role_type} 点头认同并提供了佐证信息。",
            "withhold": f"{target_agent.role_type} 沉默片刻，没有正面回应。",
            "deflect": f"{target_agent.role_type} 试图把话题引到别的方向。",
            "mislead": f"{target_agent.role_type} 给出了一段模棱两可的回答。",
            "counter_claim": f"{target_agent.role_type} 提出了一个完全不同的说法。",
            "contact": f"{target_agent.role_type} 表示需要通过其他渠道核实。",
            "coordinate": f"{target_agent.role_type} 表示愿意配合后续行动。",
            "deny": f"{target_agent.role_type} 直接否认了相关说法。",
        }
        return mapping.get(source_action)

    def _match_session_refs(self, *, actor_agent_id: str, target_entity_id: str | None, interaction_sessions: list) -> list[str]:
        matched: list[str] = []
        for item in interaction_sessions:
            participant_ids = set(item.participant_agent_ids if hasattr(item, "participant_agent_ids") else item.get("participant_agent_ids", []))
            if actor_agent_id in participant_ids:
                matched.append(item.session_id if hasattr(item, "session_id") else item.get("session_id"))
        return [item for item in matched if item]
