from __future__ import annotations

from collections import defaultdict

from app.simulation.schemas import InteractionSession
from app.simulation.schemas import InteractionTurn


class InteractionEngine:
    def build_sessions(
        self,
        *,
        round_no: int,
        accepted_actions: list,
        decision_results_by_agent: dict[str, object],
        agents_by_id: dict[str, object],
    ) -> list[InteractionSession]:
        sessions: list[InteractionSession] = []
        target_groups: dict[str, list] = defaultdict(list)
        broad_actions: list = []
        for action in accepted_actions:
            if action.target_entity_id:
                target_groups[action.target_entity_id].append(action)
            else:
                broad_actions.append(action)

        session_index = 1
        for target_entity_id, actions in target_groups.items():
            sessions.append(
                self._build_targeted_session(
                    session_id=f"round-{round_no}-session-{session_index}",
                    round_no=round_no,
                    target_entity_id=target_entity_id,
                    actions=actions,
                    decision_results_by_agent=decision_results_by_agent,
                    agents_by_id=agents_by_id,
                )
            )
            session_index += 1

        public_session = self._build_public_session(
            session_id=f"round-{round_no}-session-{session_index}",
            round_no=round_no,
            actions=broad_actions,
            decision_results_by_agent=decision_results_by_agent,
            agents_by_id=agents_by_id,
        )
        if public_session is not None:
            sessions.append(public_session)
        return sessions

    def _build_targeted_session(
        self,
        *,
        session_id: str,
        round_no: int,
        target_entity_id: str,
        actions: list,
        decision_results_by_agent: dict[str, object],
        agents_by_id: dict[str, object],
    ) -> InteractionSession:
        participants: list[str] = []
        turns: list[InteractionTurn] = []
        shared_information: list[dict] = []
        for turn_index, action in enumerate(actions, start=1):
            actor = agents_by_id[action.actor_agent_id]
            target_agent = next(
                (item for item in agents_by_id.values() if str(getattr(item, "entity_id", "")) == str(target_entity_id)),
                None,
            )
            decision_result = decision_results_by_agent.get(action.actor_agent_id)
            utterance = (getattr(decision_result, "utterance", None) or "").strip() if decision_result else ""
            info_bits = [str(item).strip() for item in (getattr(decision_result, "information_share", []) or []) if str(item).strip()] if decision_result else []
            if not utterance:
                utterance = self._fallback_line(role_type=actor.role_type, action_type=action.action_type, info_bits=info_bits)
            audience_ids = [str(target_agent.id)] if target_agent is not None else []
            turns.append(
                InteractionTurn(
                    turn_index=turn_index,
                    speaker_agent_id=str(actor.id),
                    speaker_role=actor.role_type,
                    audience_agent_ids=audience_ids,
                    text=utterance,
                    intent=self._intent_for_action(action.action_type),
                    shared_information=info_bits[:3],
                    hidden_intent=self._hidden_intent_for_role(actor.role_type, action.action_type),
                    visibility="private" if target_agent is not None else "group",
                )
            )
            shared_information.extend(
                {
                    "speaker_agent_id": str(actor.id),
                    "content": item,
                }
                for item in info_bits[:3]
            )
            participants.append(str(actor.id))
            if target_agent is not None:
                participants.append(str(target_agent.id))
                reply_text = self._response_line(target_agent.role_type, action.action_type)
                turns.append(
                    InteractionTurn(
                        turn_index=len(turns) + 1,
                        speaker_agent_id=str(target_agent.id),
                        speaker_role=target_agent.role_type,
                        audience_agent_ids=[str(actor.id)],
                        text=reply_text,
                        intent="respond",
                        shared_information=[],
                        hidden_intent=self._hidden_intent_for_role(target_agent.role_type, "respond"),
                        visibility="private",
                    )
                )
        unique_participants = list(dict.fromkeys(participants))
        participant_roles = [agents_by_id[agent_id].role_type for agent_id in unique_participants if agent_id in agents_by_id]
        return InteractionSession(
            session_id=session_id,
            round_no=round_no,
            session_type="targeted_exchange" if len(unique_participants) <= 2 else "group_discussion",
            topic="围绕关键对象的交互与试探",
            visibility="private" if len(unique_participants) <= 2 else "group",
            starter_agent_id=actions[0].actor_agent_id if actions else None,
            participant_agent_ids=unique_participants,
            participant_roles=participant_roles,
            turns=turns,
            outcome={
                "new_information_count": len(shared_information),
                "shared_information": shared_information[:8],
                "interaction_action_types": [item.action_type for item in actions[:8]],
            },
        )

    def _build_public_session(
        self,
        *,
        session_id: str,
        round_no: int,
        actions: list,
        decision_results_by_agent: dict[str, object],
        agents_by_id: dict[str, object],
    ) -> InteractionSession | None:
        visible_agents = []
        turns: list[InteractionTurn] = []
        shared_information: list[dict] = []
        for action in actions:
            actor = agents_by_id[action.actor_agent_id]
            decision_result = decision_results_by_agent.get(action.actor_agent_id)
            utterance = (getattr(decision_result, "utterance", None) or "").strip() if decision_result else ""
            info_bits = [str(item).strip() for item in (getattr(decision_result, "information_share", []) or []) if str(item).strip()] if decision_result else []
            if not utterance and not info_bits:
                continue
            visible_agents.append(str(actor.id))
            turns.append(
                InteractionTurn(
                    turn_index=len(turns) + 1,
                    speaker_agent_id=str(actor.id),
                    speaker_role=actor.role_type,
                    audience_agent_ids=[],
                    text=utterance or self._fallback_line(actor.role_type, action.action_type, info_bits),
                    intent=self._intent_for_action(action.action_type),
                    shared_information=info_bits[:3],
                    hidden_intent=self._hidden_intent_for_role(actor.role_type, action.action_type),
                    visibility="public",
                )
            )
            shared_information.extend(
                {
                    "speaker_agent_id": str(actor.id),
                    "content": item,
                }
                for item in info_bits[:3]
            )
        if not turns:
            return None
        unique_participants = list(dict.fromkeys(visible_agents))
        return InteractionSession(
            session_id=session_id,
            round_no=round_no,
            session_type="public_discussion" if len(unique_participants) > 2 else "public_statement",
            topic="围绕当前局势的公开讨论",
            visibility="public",
            starter_agent_id=unique_participants[0] if unique_participants else None,
            participant_agent_ids=unique_participants,
            participant_roles=[agents_by_id[agent_id].role_type for agent_id in unique_participants if agent_id in agents_by_id],
            turns=turns,
            outcome={
                "new_information_count": len(shared_information),
                "shared_information": shared_information[:10],
                "public_signal_strength": round(min(1.0, 0.15 * len(turns)), 2),
            },
        )

    def _fallback_line(self, role_type: str, action_type: str, info_bits: list[str]) -> str:
        if info_bits:
            return f"{role_type} 表示：{'；'.join(info_bits[:2])}"
        mapping = {
            "collect": "我需要继续收集线索，暂时不下结论。",
            "verify": "这些细节还需要进一步核验。",
            "question": "你的说法里还有关键点没有解释清楚。",
            "speak": "我可以补充一些目前看到的信息。",
            "clarify": "我需要澄清刚才那段信息的上下文。",
            "respond": "我会对当前问题做出回应，但有所保留。",
            "hide": "这件事我现在不方便展开。",
            "deny": "我不认可这个指向和判断。",
            "withhold": "我暂时只说到这里。",
            "contact": "我需要先与相关人沟通后再回应。",
            "coordinate": "我们需要统一一下当前的应对方式。",
            "amplify": "这条信息值得扩大影响范围。",
            "spread": "这件事会迅速扩散出去。",
        }
        return mapping.get(action_type, f"{role_type} 正在根据当前局势推进 {action_type}。")

    def _response_line(self, role_type: str, action_type: str) -> str:
        mapping = {
            "question": f"{role_type} 回应得很谨慎，只透露了部分细节。",
            "collect": f"{role_type} 对被持续关注表现出明显戒备。",
            "verify": f"{role_type} 试图重述先前的事实链。",
            "hide": f"{role_type} 的态度变得更封闭。",
            "deny": f"{role_type} 继续否认相关指控。",
        }
        return mapping.get(action_type, f"{role_type} 对当前交流做出了即时回应。")

    def _intent_for_action(self, action_type: str) -> str:
        mapping = {
            "collect": "probe",
            "verify": "probe",
            "question": "probe",
            "speak": "inform",
            "clarify": "clarify",
            "respond": "respond",
            "hide": "conceal",
            "deny": "defend",
            "withhold": "conceal",
            "contact": "coordinate",
            "coordinate": "coordinate",
            "amplify": "persuade",
            "spread": "broadcast",
        }
        return mapping.get(action_type, "inform")

    def _hidden_intent_for_role(self, role_type: str, action_type: str) -> str | None:
        if role_type == "suspect":
            return "protect_self" if action_type in {"hide", "deny", "withhold"} else "shape_narrative"
        if role_type == "investigator":
            return "surface_inconsistency"
        if role_type == "witness":
            return "control_exposure"
        return None
