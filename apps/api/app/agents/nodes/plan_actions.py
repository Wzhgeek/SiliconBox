from __future__ import annotations

from app.agents.contracts import PlanActionsOutput
from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import get_agent_llm
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_action_reason
from app.agents.prompts import build_plan_actions_prompt


def plan_actions(state: dict) -> dict:
    agent_context = state["agent_context"]
    action_space = list(agent_context.get("action_space", []))
    if not action_space:
        return {"candidate_actions": []}
    round_no = agent_context["observation"]["round_no"]
    llm_error: str | None = None
    project_id = state.get("project_id")
    llm_mode = state.get("llm_mode")

    llm_enabled = state.get("use_llm", True)
    llm = get_agent_llm("simulation_plan", project_id=project_id, mode=llm_mode) if llm_enabled else None
    if llm is not None:
        try:
            llm_result = invoke_structured_json_with_raw(
                PlanActionsOutput,
                build_plan_actions_prompt(agent_context),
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
                            "decision_source": "llm_deepseek",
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
                        "decision_source": "llm_deepseek",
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
                return {
                    "candidate_actions": valid_actions,
                    "llm_raw_plan": {
                        **build_provider_metadata("simulation_plan", project_id=project_id, mode=llm_mode),
                        "raw_content": llm_result.raw_content,
                        "raw_json_text": llm_result.raw_json_text,
                        "parsed": result.model_dump(),
                    },
                }
        except Exception as exc:
            # Fall back to deterministic planning to keep the engine available.
            llm_error = f"{type(exc).__name__}: {exc}"

    primary_action = action_space[0]
    secondary_action = action_space[1] if len(action_space) > 1 else primary_action

    actions = [
        {
            "actor_agent_id": agent_context["agent_id"],
            "actor_entity_id": agent_context["entity_id"],
            "action_type": primary_action,
            "decision_source": "fallback_rule",
            "target_entity_id": None,
            "target_event_id": None,
            "parameters": {"round_no": round_no, "priority": 1},
            "reason": _build_fallback_reason(agent_context, primary_action, round_no),
            "confidence": 0.82,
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
                "decision_source": "fallback_rule",
                "target_entity_id": None,
                "target_event_id": None,
                "parameters": {"round_no": round_no, "priority": 2},
                "reason": _build_fallback_reason(agent_context, secondary_action, round_no),
                "confidence": 0.68,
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
    return build_action_reason(agent_context["role_type"], action_type, round_no)
