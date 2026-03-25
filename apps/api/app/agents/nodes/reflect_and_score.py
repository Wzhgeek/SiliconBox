from __future__ import annotations

from app.agents.contracts import ReflectionOutput
from app.agents.llm_client import get_agent_llm
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_reflection_prompt


def reflect_and_score(state: dict) -> dict:
    candidate_actions = list(state.get("candidate_actions", []))
    if not candidate_actions:
        return {
            "reflection_notes": ["no_available_action"],
            "llm_raw_reflection": {"provider": "none", "error": "no_available_action"},
            "final_decision": {"summary": "当前无可执行动作", "confidence": 0.0, "selected_action_type": None},
        }

    llm_enabled = state.get("use_llm_reflection", False)
    llm = get_agent_llm() if llm_enabled else None
    if llm is not None:
        try:
            llm_result = invoke_structured_json_with_raw(
                ReflectionOutput,
                build_reflection_prompt(state["agent_context"], candidate_actions),
            )
            result = llm_result.parsed
            return {
                "reflection_notes": result.notes or [f"selected:{result.selected_action_type or 'unknown'}"],
                "llm_raw_reflection": {
                    "provider": "deepseek",
                    "raw_content": llm_result.raw_content,
                    "raw_json_text": llm_result.raw_json_text,
                    "parsed": result.model_dump(),
                },
                "final_decision": {
                    "summary": result.summary,
                    "selected_action_type": result.selected_action_type,
                    "rationale": result.rationale,
                    "priority_score": result.priority_score,
                    "risk_score": result.risk_score,
                    "confidence": result.confidence,
                },
            }
        except Exception as exc:
            # Fall back to deterministic scoring when the model call fails.
            llm_error = f"{type(exc).__name__}: {exc}"
        else:
            llm_error = None
    else:
        llm_error = "llm_not_configured"

    candidate_actions.sort(key=lambda item: item.get("confidence", 0.0), reverse=True)
    top_action = candidate_actions[0]
    risk_score = _estimate_risk(state["agent_context"]["role_type"], top_action["action_type"])
    return {
        "reflection_notes": [f"selected:{top_action['action_type']}"],
        "llm_raw_reflection": {"provider": "fallback" if llm_enabled else "llm_disabled", "error": llm_error},
        "final_decision": {
            "summary": f"优先执行 {top_action['action_type']}",
            "selected_action_type": top_action["action_type"],
            "rationale": "按当前置信度和场景约束，优先执行最高优先级动作。",
            "priority_score": round(min(1.0, top_action.get("confidence", 0.0) + 0.1), 2),
            "risk_score": risk_score,
            "confidence": top_action.get("confidence", 0.0),
        },
    }


def _estimate_risk(role_type: str, action_type: str) -> float:
    if role_type == "suspect":
        return 0.74 if action_type in {"hide", "deny"} else 0.58
    if role_type == "official":
        return 0.48 if action_type in {"respond", "clarify"} else 0.62
    if role_type == "witness":
        return 0.4 if action_type == "speak" else 0.55
    return 0.45 if action_type in {"verify", "collect"} else 0.6
