from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed

import json

from app.agents.contracts import CombinedDecisionOutput
from app.agents.contracts import ToolLoopResult
from app.agents.llm_client import build_provider_metadata
from app.agents.context_builder import _trim_metrics
from app.agents.context_builder import build_agent_context
from app.agents.graph_builder import build_agent_graph
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.llm_client import invoke_tool_loop
from app.agents.prompts import build_combined_decision_prompt
from app.simulation.schemas import CandidateAction
from app.simulation.schemas import DecisionResult
from app.simulation.schemas import WorldStateSnapshot


def _resolved_invoke_metadata(task: str, *, project_id, mode: str | None) -> dict:
    metadata = build_provider_metadata(task, project_id=project_id, mode=mode)
    if metadata.get("provider"):
        return metadata
    return {
        **metadata,
        "source": metadata.get("source") or "invoke_only",
        "provider": "resolved_llm",
        "model": metadata.get("model") or "unknown",
    }


class DecisionEngine:
    def __init__(self) -> None:
        self.agent_graph = build_agent_graph()
        self._executor = ThreadPoolExecutor(max_workers=8)

    def shutdown(self) -> None:
        """Shut down the persistent thread pool executor."""
        self._executor.shutdown(wait=True)

    def plan(
        self,
        *,
        agents: list,
        world_state: WorldStateSnapshot,
        recent_events: list[dict],
        intervention_context: dict | None = None,
        use_llm_plan: bool = False,
        use_llm_reflection: bool = False,
        project_id=None,
        llm_mode: str = "balanced",
    ) -> list[DecisionResult]:
        results_by_agent: dict[str, DecisionResult] = {}
        future_map = {
            self._executor.submit(
                self._plan_single_agent,
                agent=agent,
                world_state=world_state,
                recent_events=recent_events,
                intervention_context=intervention_context,
                use_llm_plan=use_llm_plan,
                use_llm_reflection=use_llm_reflection,
                project_id=project_id,
                llm_mode=llm_mode,
            ): str(agent.id)
            for agent in agents
        }
        for future in as_completed(future_map):
            result = future.result()
            results_by_agent[result.agent_id] = result
        return [results_by_agent[str(agent.id)] for agent in agents if str(agent.id) in results_by_agent]

    def _plan_single_agent(
        self,
        *,
        agent,
        world_state: WorldStateSnapshot,
        recent_events: list[dict],
        intervention_context: dict | None,
        use_llm_plan: bool,
        use_llm_reflection: bool,
        project_id,
        llm_mode: str,
    ) -> DecisionResult:
        if use_llm_plan:
            # Tool-loop path: build compact context, let LLM query on-demand
            context = build_agent_context(
                agent=agent,
                world_state=world_state,
                recent_events=recent_events,
                intervention_context=intervention_context,
                compact=True,
            )
            context_dict = context.to_dict()
            persona = context_dict.get("persona", {})
            display_name = str(
                persona.get("display_name")
                or persona.get("entity_name")
                or context.agent_id
                or "你"
            ).strip()
            role_type = context.role_type

            system_prompt = (
                f"你是{display_name}（{role_type}）| 第{world_state.round_no}轮\n"
                f"目标: {context.goals} | 行动: {context.action_space}\n"
                f"指标: {json.dumps(_trim_metrics(world_state.metrics), ensure_ascii=False)}\n"
                f"私有信息: {persona.get('private_truth', {})}\n\n"
                "用工具查询信息后输出决策 JSON。"
                " 决策字段: summary, selected_action_type, rationale(2-5句), priority_score, risk_score, confidence(0-1), utterance, information_share[], notes[]。"
                " JSON 不换行，保持紧凑。"
            )

            # Convert agent_states and interaction_sessions to dicts for tool queries
            agent_states_dicts = [dict(s) if hasattr(s, 'items') else s for s in (world_state.agent_states or [])]
            interaction_dicts = [
                s.to_dict() if hasattr(s, 'to_dict') else (dict(s) if hasattr(s, 'items') else s)
                for s in (world_state.interaction_sessions or [])
            ]
            tool_loop_result = invoke_tool_loop(
                system_prompt=system_prompt,
                task="agent_tool_loop",
                project_id=project_id,
                mode=llm_mode,
                max_turns=3,
                agent_states=agent_states_dicts,
                interaction_sessions=interaction_dicts,
            )

            # Only trust tool loop results if the LLM actually made tool calls.
            # If it just output a decision without querying anything, fall through
            # to the standard combined-decision path.
            tool_loop_used_tools = len(tool_loop_result.tool_calls) > 0

            # Build a graph_result dict from the tool loop output
            graph_result = None
            if tool_loop_used_tools:
                graph_result = self._build_graph_result_from_tool_loop(
                    context=context,
                    tool_loop_result=tool_loop_result,
                    project_id=project_id,
                    mode=llm_mode,
                    world_state=world_state,
                )
            if graph_result is not None:
                return self._build_decision_result(context=context, graph_result=graph_result)

            # Fall through to combined decision if tool loop didn't produce valid output
            context = build_agent_context(
                agent=agent,
                world_state=world_state,
                recent_events=recent_events,
                intervention_context=intervention_context,
            )
            if use_llm_reflection:
                combined_result = self._invoke_combined_decision(context.to_dict(), project_id=project_id, mode=llm_mode)
                if combined_result is not None:
                    return self._build_decision_result(context=context, graph_result=combined_result)

        # Fallback (non-LLM or tool-loop fallback)
        context = build_agent_context(
            agent=agent,
            world_state=world_state,
            recent_events=recent_events,
            intervention_context=intervention_context,
        )
        if use_llm_plan and use_llm_reflection:
            combined_result = self._invoke_combined_decision(context.to_dict(), project_id=project_id, mode=llm_mode)
            if combined_result is not None:
                return self._build_decision_result(context=context, graph_result=combined_result)

        graph_result = self.agent_graph.invoke(
            {
                "agent_context": context.to_dict(),
                "use_llm": use_llm_plan,
                "use_llm_reflection": use_llm_reflection,
                "project_id": str(project_id) if project_id else None,
                "llm_mode": llm_mode,
            },
            config={"configurable": {"thread_id": f"agent-{context.agent_id}-round-{world_state.round_no}"}},
        )
        return self._build_decision_result(context=context, graph_result=graph_result)

    def _build_graph_result_from_tool_loop(
        self,
        *,
        context,
        tool_loop_result: ToolLoopResult,
        project_id,
        mode: str,
        world_state: WorldStateSnapshot,
    ) -> dict | None:
        """Convert the tool-loop result into a graph_result dict compatible with _build_decision_result."""
        if not tool_loop_result.final_response:
            return None

        # Parse the final response as JSON
        try:
            # Try to extract JSON from the text
            import re
            fenced = re.search(r"```json\s*(\{.*?\})\s*```", tool_loop_result.final_response, re.DOTALL)
            if fenced:
                parsed = json.loads(fenced.group(1))
            else:
                bracket = re.search(r"(\{.*\})", tool_loop_result.final_response, re.DOTALL)
                if bracket:
                    parsed = json.loads(bracket.group(1))
                else:
                    parsed = json.loads(tool_loop_result.final_response)
        except (json.JSONDecodeError, Exception):
            return None

        selected_action_type = parsed.get("selected_action_type")
        context_dict = context.to_dict()
        agent_id = context.agent_id
        entity_id = context.entity_id

        # Build tool use summary for the observation
        tool_summary_lines: list[str] = []
        for tc in tool_loop_result.tool_calls:
            status = "成功" if tc.success else "失败"
            tool_summary_lines.append(f"[{status}] {tc.tool_name}({tc.arguments})")

        return {
            "observation_summary": {
                "round_no": world_state.round_no,
                "tool_calls": len(tool_loop_result.tool_calls),
                "tool_loop_turns": tool_loop_result.turn_count,
                "tool_loop_terminated_by": tool_loop_result.terminated_by,
                "tool_summary": "\n".join(tool_summary_lines),
            },
            "belief_updates": {"beliefs": list(context.beliefs)},
            "candidate_actions": [
                {
                    "actor_agent_id": agent_id,
                    "actor_entity_id": entity_id,
                    "action_type": item.get("action_type", ""),
                    "decision_source": "llm_tool_loop",
                    "target_entity_id": item.get("target_entity_id"),
                    "target_event_id": item.get("target_event_id"),
                    "parameters": {**item.get("parameters", {}), "round_no": world_state.round_no},
                    "reason": item.get("reason", f"基于工具查询结果优先执行 {item.get('action_type', '')}"),
                    "confidence": float(item.get("confidence", 0.74)),
                    "llm_error": None,
                    "preconditions": list(item.get("preconditions", [])),
                    "expected_effects": list(item.get("expected_effects", [])),
                }
                for item in parsed.get("candidate_actions", [])
            ] if parsed.get("candidate_actions") else [
                {
                    "actor_agent_id": agent_id,
                    "actor_entity_id": entity_id,
                    "action_type": selected_action_type or "",
                    "decision_source": "llm_tool_loop",
                    "target_entity_id": None,
                    "target_event_id": None,
                    "parameters": {"round_no": world_state.round_no},
                    "reason": parsed.get("rationale", f"基于工具查询结果优先执行 {selected_action_type or ''}"),
                    "confidence": float(parsed.get("confidence", 0.74)),
                    "llm_error": None,
                    "preconditions": [],
                    "expected_effects": [],
                }
            ],
            "reflection_notes": list(parsed.get("notes", [])),
            "llm_raw_plan": {
                **_resolved_invoke_metadata("agent_tool_loop", project_id=project_id, mode=mode),
                "raw_content": tool_loop_result.final_response,
                "raw_json_text": json.dumps(parsed, ensure_ascii=False),
                "parsed": parsed,
                "tool_calls": [tc.model_dump() for tc in tool_loop_result.tool_calls],
            },
            "llm_raw_reflection": {
                **_resolved_invoke_metadata("agent_tool_loop", project_id=project_id, mode=mode),
                "raw_content": tool_loop_result.final_response,
                "raw_json_text": json.dumps(parsed, ensure_ascii=False),
                "parsed": parsed,
            },
            "final_decision": {
                "summary": parsed.get("summary", ""),
                "selected_action_type": selected_action_type,
                "rationale": parsed.get("rationale"),
                "priority_score": parsed.get("priority_score"),
                "risk_score": parsed.get("risk_score"),
                "confidence": parsed.get("confidence"),
                "utterance": parsed.get("utterance"),
                "information_share": list(parsed.get("information_share", [])),
            },
        }

    def _invoke_combined_decision(self, agent_context: dict, *, project_id=None, mode: str = "balanced") -> dict | None:
        # Try full prompt first, then retry once with simplified context on failure.
        attempts = [
            ("full", lambda: build_combined_decision_prompt(agent_context)),
            ("retry", lambda: self._build_combined_retry_prompt(agent_context)),
        ]
        for attempt_name, build_prompt in attempts:
            try:
                llm_result = invoke_structured_json_with_raw(
                    CombinedDecisionOutput,
                    build_prompt(),
                    task="simulation_decision",
                    project_id=project_id,
                    mode=mode,
                )
                parsed = llm_result.parsed
                if not parsed.candidate_actions:
                    continue
                return self._format_combined_result(agent_context, llm_result, parsed, project_id, mode)
            except Exception:
                if attempt_name == "retry":
                    return None
                continue
        return None

    def _format_combined_result(self, agent_context: dict, llm_result, parsed, project_id, mode: str) -> dict:
        return {
            "observation_summary": {
                "round_no": agent_context["observation"]["round_no"],
                "visible_event_count": len(agent_context["observation"].get("visible_event_ids", [])),
                "known_entity_count": len(agent_context["observation"].get("known_entities", [])),
                "known_relation_count": len(agent_context["observation"].get("known_relations", [])),
                "graph_neighbor_count": len(agent_context["observation"].get("graph_neighbors", [])),
                "active_metrics": agent_context["observation"].get("local_metrics", {}),
            },
            "belief_updates": {"beliefs": list(agent_context.get("beliefs", []))},
            "candidate_actions": [
                {
                    "actor_agent_id": agent_context["agent_id"],
                    "actor_entity_id": agent_context["entity_id"],
                    "action_type": item if isinstance(item, str) else item.action_type,
                    "decision_source": "llm_combined_decision",
                    "target_entity_id": None if isinstance(item, str) else item.target_entity_id,
                    "target_event_id": None if isinstance(item, str) else item.target_event_id,
                    "parameters": {"round_no": agent_context["observation"]["round_no"]} if isinstance(item, str) else {**(item.parameters or {}), "round_no": agent_context["observation"]["round_no"]},
                    "reason": (
                        item.reason
                        if not isinstance(item, str)
                        else f"基于当前图谱与上下文优先执行 {item}"
                    ),
                    "confidence": 0.74 if isinstance(item, str) else item.confidence,
                    "llm_error": None,
                    "preconditions": [] if isinstance(item, str) else item.preconditions,
                    "expected_effects": [f"llm_selected_{item}"] if isinstance(item, str) else (item.expected_effects or []),
                }
                for item in parsed.candidate_actions
            ],
            "reflection_notes": list(parsed.notes or []),
            "llm_raw_plan": {
                **_resolved_invoke_metadata("simulation_decision", project_id=project_id, mode=mode),
                "raw_content": llm_result.raw_content,
                "raw_json_text": llm_result.raw_json_text,
                "parsed": parsed.model_dump(),
            },
            "llm_raw_reflection": {
                **_resolved_invoke_metadata("simulation_decision", project_id=project_id, mode=mode),
                "raw_content": llm_result.raw_content,
                "raw_json_text": llm_result.raw_json_text,
                "parsed": parsed.model_dump(),
            },
            "final_decision": {
                "summary": parsed.summary,
                "selected_action_type": parsed.selected_action_type,
                "rationale": parsed.rationale,
                "priority_score": parsed.priority_score,
                "risk_score": parsed.risk_score,
                "confidence": parsed.confidence,
                "utterance": parsed.utterance,
                "information_share": list(parsed.information_share or []),
            },
        }

    def _build_combined_retry_prompt(self, agent_context: dict) -> str:
        """简化版 retry prompt——减少 context 长度，聚焦核心信息，提高成功率。"""
        obs = agent_context.get("observation", {})
        local_metrics = obs.get("local_metrics", {})
        action_space = list(agent_context.get("action_space", []))
        recent_events = [e.get("title", "") for e in (obs.get("visible_events", []) or [])[-2:]]
        known_entities = [e for e in (obs.get("known_entities", []) or [])[:4]]
        persona = agent_context.get("persona_json", {})
        if isinstance(persona, dict):
            display = str(persona.get("display_name") or persona.get("entity_name") or agent_context.get("agent_id", "") or "")
        else:
            display = ""
        return (
            f"你是{display or agent_context.get('role_type', '角色')}，{agent_context.get('role_type', '')}。"
            f"action_space={action_space}  "
            f"已知实体={known_entities}  "
            f"最近事件={recent_events}  "
            f"探索模式={'是' if local_metrics.get('exploration_mode') else '否'}"
            f"\n请从 action_space 选最多2个候选动作，再选一个优先执行。直接输出 JSON。格式："
            '{"candidate_actions":[{"action_type":"...","reason":"...","confidence":0.0}],"summary":"...","selected_action_type":"...","rationale":"...","priority_score":0.0,"risk_score":0.0,"confidence":0.0,"utterance":"...","information_share":["..."]}。'
        )

    def _build_decision_result(self, *, context, graph_result: dict) -> DecisionResult:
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
        return DecisionResult(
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
            utterance=final_decision.get("utterance"),
            information_share=list(final_decision.get("information_share") or []),
            reflection_notes=list(graph_result.get("reflection_notes") or []),
            llm_raw_plan=dict(graph_result.get("llm_raw_plan") or {}),
            llm_raw_reflection=dict(graph_result.get("llm_raw_reflection") or {}),
        )


def _map_provider_to_source_method(provider: str | None) -> str:
    if provider and provider not in {"fallback", "none", "llm_disabled", "not_used"}:
        return "real_llm"
    if provider in {"fallback", "none"}:
        return "template_fallback"
    if provider == "llm_disabled":
        return "llm_disabled"
    if provider == "not_used":
        return "not_used"
    return "template_fallback"
