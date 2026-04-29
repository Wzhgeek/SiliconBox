from __future__ import annotations

import json
import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed

from app.simulation.scenario_adapters import get_scenario_adapter
from app.simulation.schemas import InteractionSession
from app.simulation.schemas import InteractionTurn

logger = logging.getLogger(__name__)

_DIALOGUE_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="dialogue")


class InteractionEngine:
    def build_sessions(
        self,
        *,
        scenario_type: str,
        round_no: int,
        accepted_actions: list,
        decision_results_by_agent: dict[str, object],
        agents_by_id: dict[str, object],
        use_llm_dialogue: bool = False,
        project_id=None,
        llm_mode: str = "balanced",
        agent_states: list[dict] | None = None,
    ) -> list[InteractionSession]:
        adapter = get_scenario_adapter(scenario_type)
        target_groups: dict[str, list] = defaultdict(list)
        broad_actions: list = []
        agents_by_entity_id: dict[str, object] = {
            str(agent.entity_id): agent for agent in agents_by_id.values()
        }
        # Build per-entity dialogue history for repetition prevention
        dialogue_history_by_entity: dict[str, str] = {}
        if agent_states:
            for st in agent_states:
                eid = str(st.get("entity_id", ""))
                dhist = list(st.get("dialogue_history", []))[-5:]
                if dhist:
                    lines = [
                        f"第{entry.get('round','?')}轮: 「{entry.get('utterance','')[:100]}」"
                        for entry in dhist
                        if entry.get("utterance")
                    ]
                    if lines:
                        dialogue_history_by_entity[eid] = "\n".join(lines)
        for action in accepted_actions:
            if action.target_entity_id:
                target_groups[action.target_entity_id].append(action)
            else:
                broad_actions.append(action)

        if use_llm_dialogue and len(target_groups) > 1:
            futures = {}
            for idx, (target_entity_id, actions) in enumerate(target_groups.items(), start=1):
                future = _DIALOGUE_EXECUTOR.submit(
                    self._build_targeted_session,
                    session_id=f"round-{round_no}-session-{idx}",
                    round_no=round_no,
                    target_entity_id=target_entity_id,
                    actions=actions,
                    adapter=adapter,
                    decision_results_by_agent=decision_results_by_agent,
                    agents_by_id=agents_by_id,
                    agents_by_entity_id=agents_by_entity_id,
                    use_llm_dialogue=use_llm_dialogue,
                    project_id=project_id,
                    llm_mode=llm_mode,
                    dialogue_history_by_entity=dialogue_history_by_entity,
                )
                futures[future] = idx
            targeted_sessions: list[tuple[int, InteractionSession]] = []
            for future in as_completed(futures):
                idx = futures[future]
                try:
                    targeted_sessions.append((idx, future.result()))
                except Exception as exc:
                    logger.warning("Parallel targeted session %d failed: %s: %s", idx, type(exc).__name__, exc)
            targeted_sessions.sort(key=lambda x: x[0])
            sessions = [s for _, s in targeted_sessions]
            next_index = len(target_groups) + 1
        else:
            sessions = []
            next_index = 1
            for target_entity_id, actions in target_groups.items():
                sessions.append(
                    self._build_targeted_session(
                        session_id=f"round-{round_no}-session-{next_index}",
                        round_no=round_no,
                        target_entity_id=target_entity_id,
                        actions=actions,
                        adapter=adapter,
                        decision_results_by_agent=decision_results_by_agent,
                        agents_by_id=agents_by_id,
                        agents_by_entity_id=agents_by_entity_id,
                        use_llm_dialogue=use_llm_dialogue,
                        project_id=project_id,
                        llm_mode=llm_mode,
                        dialogue_history_by_entity=dialogue_history_by_entity,
                    )
                )
                next_index += 1

        public_session = self._build_public_session(
            session_id=f"round-{round_no}-session-{next_index}",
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
        agents_by_entity_id: dict[str, object],
        use_llm_dialogue: bool = False,
        project_id=None,
        llm_mode: str = "balanced",
        dialogue_history_by_entity: dict[str, str] | None = None,
    ) -> InteractionSession:
        participants: list[str] = []
        turns: list[InteractionTurn] = []
        shared_information: list[dict] = []
        target_agent = agents_by_entity_id.get(target_entity_id)

        # Phase 1: Build all actor turns and collect inputs for LLM responds
        actor_turn_data: list[tuple[int, object, object, str, list[str], str, str]] = []
        for turn_index, action in enumerate(actions, start=1):
            actor = agents_by_id[action.actor_agent_id]
            decision_result = decision_results_by_agent.get(action.actor_agent_id)
            utterance = (getattr(decision_result, "utterance", None) or "").strip() if decision_result else ""
            info_bits = [str(item).strip() for item in (getattr(decision_result, "information_share", []) or []) if str(item).strip()] if decision_result else []
            if not utterance:
                utterance = adapter.fallback_line(role_type=actor.role_type, action_type=action.action_type, info_bits=info_bits)
            actor_intent = adapter.intent_for_action(action.action_type)
            actor_turn_data.append((turn_index, action, actor, utterance, info_bits, actor_intent, decision_result))

        # Phase 2: Batch-parallel LLM responds (all at once, then all followups)
        target_dialogue_history = (dialogue_history_by_entity or {}).get(target_entity_id, "")
        if use_llm_dialogue and target_agent is not None and len(actor_turn_data) > 1:
            respond_futures = {}
            for idx, (turn_index, action, actor, utterance, info_bits, actor_intent, _) in enumerate(actor_turn_data):
                future = _DIALOGUE_EXECUTOR.submit(
                    self._llm_respond,
                    actor=actor,
                    target_agent=target_agent,
                    actor_utterance=utterance,
                    actor_action_type=action.action_type,
                    actor_intent=actor_intent,
                    adapter=adapter,
                    project_id=project_id,
                    llm_mode=llm_mode,
                    dialogue_history=target_dialogue_history,
                )
                respond_futures[future] = idx

            reply_texts: list[str | None] = [None] * len(actor_turn_data)
            for future in as_completed(respond_futures):
                idx = respond_futures[future]
                try:
                    reply_texts[idx] = future.result(timeout=30)
                except Exception as exc:
                    logger.warning("Batch LLM respond %d failed: %s: %s", idx, type(exc).__name__, exc)
                    reply_texts[idx] = adapter.response_line(target_agent.role_type, actor_turn_data[idx][2].role_type, actor_turn_data[idx][4].action_type)

            # Build actor dialogue history for followups (what each actor previously asked)
            actor_dialogue_by_id: dict[str, str] = {}
            if dialogue_history_by_entity:
                for _, _, actor_obj, _, _, _, _ in actor_turn_data:
                    aid = str(actor_obj.id)
                    ahist = dialogue_history_by_entity.get(str(getattr(actor_obj, "entity_id", "")), "")
                    if ahist:
                        actor_dialogue_by_id[aid] = ahist

            # Batch followups (depend on reply_texts)
            followup_futures: dict = {}
            for idx, (turn_index, action, actor, utterance, info_bits, actor_intent, _) in enumerate(actor_turn_data):
                if turn_index < len(actions):
                    actor_history = actor_dialogue_by_id.get(action.actor_agent_id, "")
                    future = _DIALOGUE_EXECUTOR.submit(
                        self._llm_followup,
                        actor=actor,
                        target_agent=target_agent,
                        prior_actor_utterance=utterance,
                        target_response=reply_texts[idx] or "",
                        action_type=action.action_type,
                        adapter=adapter,
                        project_id=project_id,
                        llm_mode=llm_mode,
                        dialogue_history=target_dialogue_history,
                    )
                    followup_futures[future] = idx
            followup_texts: list[str | None] = [None] * len(actor_turn_data)
            for future in as_completed(followup_futures):
                idx = followup_futures[future]
                try:
                    followup_texts[idx] = future.result(timeout=30)
                except Exception:
                    pass

            # Assemble turns from batch results
            for idx, (turn_index, action, actor, utterance, info_bits, actor_intent, _) in enumerate(actor_turn_data):
                audience_ids = [str(target_agent.id)] if target_agent is not None else []
                turns.append(
                    InteractionTurn(
                        turn_index=turn_index,
                        speaker_agent_id=str(actor.id),
                        speaker_role=actor.role_type,
                        audience_agent_ids=audience_ids,
                        text=utterance,
                        intent=actor_intent,
                        shared_information=info_bits[:3],
                        hidden_intent=adapter.hidden_intent_for_role(actor.role_type, action.action_type),
                        visibility="private" if target_agent is not None else "group",
                    )
                )
                shared_information.extend(
                    {"speaker_agent_id": str(actor.id), "content": item}
                    for item in info_bits[:3]
                )
                participants.append(str(actor.id))
                participants.append(str(target_agent.id))
                reply_text = reply_texts[idx]
                if reply_text is None:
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
                followup = followup_texts[idx]
                if followup:
                    turns.append(
                        InteractionTurn(
                            turn_index=len(turns) + 1,
                            speaker_agent_id=str(actor.id),
                            speaker_role=actor.role_type,
                            audience_agent_ids=[str(target_agent.id)],
                            text=followup,
                            intent="follow_up",
                            shared_information=[],
                            hidden_intent=adapter.hidden_intent_for_role(actor.role_type, action.action_type),
                            visibility="private",
                        )
                    )
        else:
            # Fallback: sequential (single action or no LLM dialogue)
            for turn_index, action in enumerate(actions, start=1):
                actor = agents_by_id[action.actor_agent_id]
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
                    {"speaker_agent_id": str(actor.id), "content": item}
                    for item in info_bits[:3]
                )
                participants.append(str(actor.id))
                if target_agent is not None:
                    participants.append(str(target_agent.id))
                    if use_llm_dialogue:
                        reply_text = self._llm_respond(
                            actor=actor,
                            target_agent=target_agent,
                            actor_utterance=utterance,
                            actor_action_type=action.action_type,
                            actor_intent=adapter.intent_for_action(action.action_type),
                            adapter=adapter,
                            project_id=project_id,
                            llm_mode=llm_mode,
                            dialogue_history=target_dialogue_history,
                        )
                    else:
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

                    if use_llm_dialogue and turn_index < len(actions):
                        followup = self._llm_followup(
                            actor=actor,
                            target_agent=target_agent,
                            prior_actor_utterance=utterance,
                            target_response=reply_text,
                            action_type=action.action_type,
                            adapter=adapter,
                            project_id=project_id,
                            llm_mode=llm_mode,
                            dialogue_history=target_dialogue_history,
                        )
                        if followup:
                            turns.append(
                                InteractionTurn(
                                    turn_index=len(turns) + 1,
                                    speaker_agent_id=str(actor.id),
                                    speaker_role=actor.role_type,
                                    audience_agent_ids=[str(target_agent.id)],
                                    text=followup,
                                    intent="follow_up",
                                    shared_information=[],
                                    hidden_intent=adapter.hidden_intent_for_role(actor.role_type, action.action_type),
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

    def _llm_respond(
        self,
        *,
        actor,
        target_agent,
        actor_utterance: str,
        actor_action_type: str,
        actor_intent: str,
        adapter,
        project_id=None,
        llm_mode: str = "balanced",
        dialogue_history: str | None = None,
    ) -> str:
        try:
            from app.agents.llm_client import invoke_structured_json_with_raw, get_agent_llm
            from app.agents.contracts import DialogueResponseOutput
            from app.agents.prompts import build_dialogue_response_prompt

            target_persona = dict(getattr(target_agent, "persona_json", None) or {})
            display_name = str(
                target_persona.get("display_name")
                or target_persona.get("entity_name")
                or getattr(target_agent, "role_type", "")
            ).strip()
            private_truth = target_persona.get("private_truth") or {}
            private_text = private_truth.get("text", "") if isinstance(private_truth, dict) else str(private_truth or "")
            is_perpetrator = private_truth.get("is_perpetrator", False) if isinstance(private_truth, dict) else False

            actor_persona = dict(getattr(actor, "persona_json", None) or {})
            actor_display = str(
                actor_persona.get("display_name")
                or actor_persona.get("entity_name")
                or getattr(actor, "role_type", "")
            ).strip()

            prompt = build_dialogue_response_prompt(
                target_name=display_name,
                target_role=getattr(target_agent, "role_type", ""),
                target_goals=list(getattr(target_agent, "goals_json", None) or []),
                target_beliefs=list(getattr(target_agent, "belief_json", None) or []) or list(getattr(target_agent, "beliefs_json", None) or []),
                private_truth=private_text,
                is_perpetrator=is_perpetrator,
                actor_name=actor_display,
                actor_role=getattr(actor, "role_type", ""),
                actor_utterance=actor_utterance,
                actor_action_type=actor_action_type,
                actor_intent=actor_intent,
                dialogue_history=dialogue_history,
            )

            llm = get_agent_llm("dialogue", project_id=project_id, mode=llm_mode)
            if llm is None:
                return adapter.response_line(getattr(target_agent, "role_type", ""), actor_action_type)

            result = invoke_structured_json_with_raw(
                DialogueResponseOutput,
                prompt,
                task="dialogue",
                project_id=project_id,
                mode=llm_mode,
            )
            if result and result.parsed and result.parsed.response_text:
                return result.parsed.response_text
        except Exception as exc:
            logger.warning("LLM dialogue response failed, falling back to template: %s: %s", type(exc).__name__, exc)

        return adapter.response_line(getattr(target_agent, "role_type", ""), actor_action_type)

    def _llm_followup(
        self,
        *,
        actor,
        target_agent,
        prior_actor_utterance: str,
        target_response: str,
        action_type: str,
        adapter,
        project_id=None,
        llm_mode: str = "balanced",
        dialogue_history: str | None = None,
    ) -> str | None:
        try:
            from app.agents.llm_client import invoke_structured_json_with_raw, get_agent_llm
            from app.agents.contracts import DialogueResponseOutput
            from app.agents.prompts import build_dialogue_followup_prompt

            actor_persona = dict(getattr(actor, "persona_json", None) or {})
            actor_display = str(
                actor_persona.get("display_name")
                or actor_persona.get("entity_name")
                or getattr(actor, "role_type", "")
            ).strip()

            target_persona = dict(getattr(target_agent, "persona_json", None) or {})
            target_display = str(
                target_persona.get("display_name")
                or target_persona.get("entity_name")
                or getattr(target_agent, "role_type", "")
            ).strip()

            prompt = build_dialogue_followup_prompt(
                actor_name=actor_display,
                actor_role=getattr(actor, "role_type", ""),
                actor_goals=list(getattr(actor, "goals_json", None) or []),
                target_name=target_display,
                target_role=getattr(target_agent, "role_type", ""),
                actor_prior=prior_actor_utterance,
                target_response=target_response,
                action_type=action_type,
                dialogue_history=dialogue_history,
            )

            llm = get_agent_llm("dialogue", project_id=project_id, mode=llm_mode)
            if llm is None:
                return None

            result = invoke_structured_json_with_raw(
                DialogueResponseOutput,
                prompt,
                task="dialogue",
                project_id=project_id,
                mode=llm_mode,
            )
            if result and result.parsed and result.parsed.response_text:
                return result.parsed.response_text
        except Exception as exc:
            logger.warning("LLM dialogue followup failed (non-fatal): %s: %s", type(exc).__name__, exc)

        return None