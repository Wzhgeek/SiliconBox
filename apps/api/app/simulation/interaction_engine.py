from __future__ import annotations

from collections import defaultdict

from app.simulation.scenario_adapters import get_scenario_adapter
from app.simulation.schemas import InteractionSession
from app.simulation.schemas import InteractionTurn


class InteractionEngine:
    def build_sessions(
        self,
        *,
        scenario_type: str,
        round_no: int,
        accepted_actions: list,
        decision_results_by_agent: dict[str, object],
        agents_by_id: dict[str, object],
    ) -> list[InteractionSession]:
        adapter = get_scenario_adapter(scenario_type)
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
                    adapter=adapter,
                    decision_results_by_agent=decision_results_by_agent,
                    agents_by_id=agents_by_id,
                )
            )
            session_index += 1

        public_session = self._build_public_session(
            session_id=f"round-{round_no}-session-{session_index}",
            round_no=round_no,
            actions=broad_actions,
            adapter=adapter,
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
        adapter,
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
                utterance = adapter.fallback_line(role_type=actor.role_type, action_type=action.action_type, info_bits=info_bits)
            audience_ids = [str(target_agent.id)] if target_agent is not None else []
            turns.append(
                InteractionTurn(
                    turn_index=turn_index,
                    speaker_agent_id=str(actor.id),
                    speaker_role=actor.role_type,
                    audience_agent_ids=audience_ids,
                    text=utterance,
                    intent=adapter.intent_for_action(action.action_type),
                    shared_information=info_bits[:3],
                    hidden_intent=adapter.hidden_intent_for_role(actor.role_type, action.action_type),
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
                reply_text = adapter.response_line(target_agent.role_type, action.action_type)
                turns.append(
                    InteractionTurn(
                        turn_index=len(turns) + 1,
                        speaker_agent_id=str(target_agent.id),
                        speaker_role=target_agent.role_type,
                        audience_agent_ids=[str(actor.id)],
                        text=reply_text,
                        intent="respond",
                        shared_information=[],
                        hidden_intent=adapter.hidden_intent_for_role(target_agent.role_type, "respond"),
                        visibility="private",
                    )
                )
        unique_participants = list(dict.fromkeys(participants))
        participant_roles = [agents_by_id[agent_id].role_type for agent_id in unique_participants if agent_id in agents_by_id]
        session_type = adapter.targeted_session_type(len(unique_participants))
        return InteractionSession(
            session_id=session_id,
            round_no=round_no,
            session_type=session_type,
            topic=adapter.targeted_session_topic(),
            visibility=adapter.targeted_session_visibility(len(unique_participants)),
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
        adapter,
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
                    text=utterance or adapter.fallback_line(actor.role_type, action.action_type, info_bits),
                    intent=adapter.intent_for_action(action.action_type),
                    shared_information=info_bits[:3],
                    hidden_intent=adapter.hidden_intent_for_role(actor.role_type, action.action_type),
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
            session_type=adapter.public_session_type(len(unique_participants)),
            topic=adapter.public_session_topic(),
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
