from __future__ import annotations

import random

from app.agents.contracts import PlanActionsOutput
from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import get_agent_llm
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_action_reason
from app.agents.prompts import build_plan_actions_prompt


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


def plan_actions(state: dict) -> dict:
    agent_context = state["agent_context"]
    action_space = list(agent_context.get("action_space", []))
    if not action_space:
        return {"candidate_actions": []}
    round_no = agent_context["observation"]["round_no"]
    llm_error: str | None = None
    project_id = state.get("project_id")
    llm_mode = state.get("llm_mode")
    local_metrics = (agent_context.get("observation") or {}).get("local_metrics", {})
    memory_trace = dict(agent_context.get("memory_trace") or {})
    exploration_mode = bool(local_metrics.get("exploration_mode", False))
    stagnation_rounds = int(local_metrics.get("stagnation_rounds", 0) or 0)
    last_selected_action = str(memory_trace.get("selected_action") or "").strip() or None

    llm_enabled = state.get("use_llm", True)
    llm = get_agent_llm("simulation_plan", project_id=project_id, mode=llm_mode) if llm_enabled else None
    if llm is not None:
        try:
            llm_result = invoke_structured_json_with_raw(
                PlanActionsOutput,
                build_plan_actions_prompt(agent_context, observation_summary=state.get("observation_summary")),
                task="simulation_plan",
                project_id=project_id,
                mode=llm_mode,
            )
            result = llm_result.parsed
            valid_actions = []
            for item in result.candidate_actions:
                if isinstance(item, str):
                    if item not in action_space:
                        continue
                    valid_actions.append(
                        {
                            "actor_agent_id": agent_context["agent_id"],
                            "actor_entity_id": agent_context["entity_id"],
                            "action_type": item,
"decision_source": "llm_plan",
                            "target_entity_id": None,
                            "target_event_id": None,
                            "parameters": {"round_no": round_no},
                            "reason": _build_fallback_reason(agent_context, item, round_no),
                            "confidence": 0.74,
                            "llm_error": None,
                            "preconditions": [],
                            "expected_effects": [f"llm_selected_{item}"],
                        }
                    )
                    continue

                if item.action_type not in action_space:
                    continue
                valid_actions.append(
                    {
                        "actor_agent_id": agent_context["agent_id"],
                        "actor_entity_id": agent_context["entity_id"],
                        "action_type": item.action_type,
                        "decision_source": "llm_plan",
                        "target_entity_id": item.target_entity_id,
                        "target_event_id": item.target_event_id,
                        "parameters": {**(item.parameters or {}), "round_no": round_no},
                        "reason": item.reason or _build_fallback_reason(agent_context, item.action_type, round_no),
                        "confidence": item.confidence or 0.74,
                        "llm_error": None,
                        "preconditions": item.preconditions,
                        "expected_effects": item.expected_effects or [f"llm_selected_{item.action_type}"],
                    }
                )
            if valid_actions:
                if exploration_mode:
                    valid_actions = _apply_exploration_bias(
                        valid_actions,
                        agent_id=agent_context["agent_id"],
                        round_no=round_no,
                        stagnation_rounds=stagnation_rounds,
                        last_selected_action=last_selected_action,
                    )
                return {
                    "candidate_actions": valid_actions,
                    "llm_raw_plan": {
                        **_resolved_invoke_metadata("simulation_plan", project_id=project_id, mode=llm_mode),
                        "raw_content": llm_result.raw_content,
                        "raw_json_text": llm_result.raw_json_text,
                        "parsed": result.model_dump(),
                    },
                }
        except Exception as exc:
            # Fall back to deterministic planning to keep the engine available.
            llm_error = f"{type(exc).__name__}: {exc}"

    primary_action, secondary_action = _pick_fallback_actions(
        action_space=action_space,
        agent_id=agent_context["agent_id"],
        round_no=round_no,
        exploration_mode=exploration_mode,
        stagnation_rounds=stagnation_rounds,
        last_selected_action=last_selected_action,
    )
    decision_source = "fallback_explore" if exploration_mode else "fallback_rule"
    primary_confidence = 0.72 if exploration_mode else 0.82
    secondary_confidence = 0.62 if exploration_mode else 0.68

    actions = [
        {
            "actor_agent_id": agent_context["agent_id"],
            "actor_entity_id": agent_context["entity_id"],
            "action_type": primary_action,
            "decision_source": decision_source,
            "target_entity_id": None,
            "target_event_id": None,
            "parameters": {"round_no": round_no, "priority": 1},
            "reason": _build_fallback_reason(agent_context, primary_action, round_no),
            "confidence": primary_confidence,
            "llm_error": llm_error,
            "preconditions": [],
            "expected_effects": [f"improve_{agent_context['role_type']}_position"],
        }
    ]

    if secondary_action != primary_action:
        actions.append(
            {
                "actor_agent_id": agent_context["agent_id"],
                "actor_entity_id": agent_context["entity_id"],
                "action_type": secondary_action,
                "decision_source": decision_source,
                "target_entity_id": None,
                "target_event_id": None,
                "parameters": {"round_no": round_no, "priority": 2},
                "reason": _build_fallback_reason(agent_context, secondary_action, round_no),
                "confidence": secondary_confidence,
                "llm_error": llm_error,
                "preconditions": [],
                "expected_effects": [f"expand_{agent_context['role_type']}_options"],
            }
        )
    return {
        "candidate_actions": actions,
        "llm_raw_plan": {
            "provider": "fallback" if llm_enabled else "llm_disabled",
            "error": llm_error,
        },
    }


def _build_fallback_reason(agent_context: dict, action_type: str, round_no: int) -> str:
    """Context-aware fallback reason based on agent role and stagnation state."""
    role = agent_context.get("role_type", "default")
    local_metrics = (agent_context.get("observation") or {}).get("local_metrics", {})
    exploration_mode = bool(local_metrics.get("exploration_mode", False))
    known_entities = (agent_context.get("observation") or {}).get("known_entities", [])
    stagnation = int(local_metrics.get("stagnation_rounds", 0) or 0)

    if exploration_mode and stagnation > 0:
        if role in {"investigator", "prosecutor", "detective"}:
            return f"第{round_no}轮：当前停滞{stagnation}轮，已收集线索不足，切换{action_type}策略以寻找突破点。"
        if role == "suspect":
            return f"第{round_no}轮：调查压力持续增加，选择{action_type}以应对当前局势。"
        if role == "witness":
            return f"第{round_no}轮：局势陷入胶着，选择{action_type}以提供新视角。"
        return f"第{round_no}轮：停滞{stagnation}轮，选择{action_type}打破僵局。"

    if role in {"investigator", "prosecutor", "detective"}:
        if action_type in {"collect", "verify"}:
            return f"第{round_no}轮：作为{role}，继续{action_type}以完善证据链。"
        if action_type in {"question", "cross_examine"}:
            target_str = f"，目标包括{known_entities[:2]}" if known_entities else ""
            return f"第{round_no}轮：对关键人物进行{action_type}{target_str}。"
        return f"第{round_no}轮：基于当前案情进展，执行{action_type}。"
    if role == "witness":
        return f"第{round_no}轮：作为目击者，{action_type}配合调查。"
    if role == "suspect":
        return f"第{round_no}轮：作为嫌疑人，{action_type}以应对当前调查。"
    if role in {"media", "journalist"}:
        return f"第{round_no}轮：跟踪案件进展，执行{action_type}。"
    if role in {"official", "government"}:
        return f"第{round_no}轮：关注公众影响，执行{action_type}。"
    if role in {"military", "general", "advisor"}:
        return f"第{round_no}轮：评估战场态势，执行{action_type}。"
    return f"第{round_no}轮：因应局势选择{action_type}，优先推进当前方案。"


def _pick_fallback_actions(
    *,
    action_space: list[str],
    agent_id: str,
    round_no: int,
    exploration_mode: bool,
    stagnation_rounds: int,
    last_selected_action: str | None,
) -> tuple[str, str]:
    primary_action = action_space[0]
    secondary_action = action_space[1] if len(action_space) > 1 else primary_action
    if not exploration_mode or len(action_space) <= 1:
        return primary_action, secondary_action

    rng = random.Random(f"{agent_id}:{round_no}:{stagnation_rounds}:fallback")
    candidate_pool = [item for item in action_space if item != last_selected_action] if last_selected_action else list(action_space)
    if not candidate_pool:
        candidate_pool = list(action_space)
    primary_action = rng.choice(candidate_pool)
    secondary_pool = [item for item in action_space if item != primary_action]
    secondary_action = rng.choice(secondary_pool) if secondary_pool else primary_action
    return primary_action, secondary_action


def _apply_exploration_bias(
    actions: list[dict],
    *,
    agent_id: str,
    round_no: int,
    stagnation_rounds: int,
    last_selected_action: str | None,
) -> list[dict]:
    if len(actions) <= 1:
        return actions
    rng = random.Random(f"{agent_id}:{round_no}:{stagnation_rounds}:bias")
    adjusted: list[dict] = []
    for item in actions:
        clone = dict(item)
        score = float(clone.get("confidence", 0.0))
        if last_selected_action and clone.get("action_type") == last_selected_action:
            score -= 0.16
        else:
            score += 0.06 + min(0.08, 0.02 * max(stagnation_rounds, 1))
        score += rng.uniform(-0.03, 0.03)
        clone["confidence"] = round(min(0.99, max(0.05, score)), 2)
        adjusted.append(clone)
    adjusted.sort(key=lambda item: float(item.get("confidence", 0.0)), reverse=True)
    return adjusted
