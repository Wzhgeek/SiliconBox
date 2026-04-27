from __future__ import annotations

from app.agents.contracts import ReflectionOutput
from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import get_agent_llm
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_reflection_prompt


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


def reflect_and_score(state: dict) -> dict:
    candidate_actions = list(state.get("candidate_actions", []))
    if not candidate_actions:
        return {
            "reflection_notes": ["no_available_action"],
            "llm_raw_reflection": {"provider": "none", "error": "no_available_action"},
            "final_decision": {"summary": "当前无可执行动作", "confidence": 0.0, "selected_action_type": None},
        }

    candidate_actions.sort(key=lambda item: item.get("confidence", 0.0), reverse=True)
    local_metrics = ((state.get("agent_context") or {}).get("observation") or {}).get("local_metrics", {})
    exploration_mode = bool(local_metrics.get("exploration_mode", False))
    if not exploration_mode:
        early_decision = _build_fast_path_decision(state, candidate_actions)
        if early_decision is not None:
            return early_decision

    project_id = state.get("project_id")
    llm_mode = state.get("llm_mode")
    llm_enabled = state.get("use_llm_reflection", False)
    llm = get_agent_llm("simulation_reflection", project_id=project_id, mode=llm_mode) if llm_enabled else None
    if llm is not None:
        try:
            llm_result = invoke_structured_json_with_raw(
                ReflectionOutput,
                build_reflection_prompt(state["agent_context"], candidate_actions),
                task="simulation_reflection",
                project_id=project_id,
                mode=llm_mode,
            )
            result = llm_result.parsed
            return {
                "reflection_notes": result.notes or [f"selected:{result.selected_action_type or 'unknown'}"],
                "llm_raw_reflection": {
                    **_resolved_invoke_metadata("simulation_reflection", project_id=project_id, mode=llm_mode),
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

    top_action = candidate_actions[0]
    risk_score = _estimate_risk(state["agent_context"]["role_type"], top_action["action_type"])
    local_metrics = ((state.get("agent_context") or {}).get("observation") or {}).get("local_metrics", {})
    stagnation = int(local_metrics.get("stagnation_rounds", 0) or 0)
    return {
        "reflection_notes": [f"selected:{top_action['action_type']}"],
        "llm_raw_reflection": {"provider": "fallback" if llm_enabled else "llm_disabled", "error": llm_error},
        "final_decision": {
            "summary": f"优先执行 {top_action['action_type']}",
            "selected_action_type": top_action["action_type"],
            "rationale": _fallback_rationale(state["agent_context"]["role_type"], top_action["action_type"], stagnation),
            "priority_score": round(min(1.0, top_action.get("confidence", 0.0) + 0.1), 2),
            "risk_score": risk_score,
            "confidence": top_action.get("confidence", 0.0),
        },
    }


def _fallback_rationale(role: str, action_type: str, stagnation: int) -> str:
    """Context-aware fallback rationale based on role and stagnation (fix 5)."""
    stagnation_hint = f"，目前停滞{stagnation}轮" if stagnation > 0 else ""
    if role in {"investigator", "prosecutor", "detective"}:
        return f"根据当前调查进展{stagnation_hint}，按优先顺序执行{action_type}以获取新线索。"
    if role == "suspect":
        return f"评估自身处境{stagnation_hint}，选择{action_type}以控制事态发展。"
    if role == "witness":
        return f"根据已知信息{stagnation_hint}，决定{action_type}配合或应对当前局势。"
    return f"基于现有判断{stagnation_hint}，优先执行{action_type}。"


def _build_fast_path_decision(state: dict, candidate_actions: list[dict]) -> dict | None:
    top_action = candidate_actions[0]
    second_confidence = candidate_actions[1].get("confidence", 0.0) if len(candidate_actions) > 1 else 0.0
    top_confidence = top_action.get("confidence", 0.0)
    if len(candidate_actions) == 1 or top_confidence >= 0.85 or (top_confidence - second_confidence) >= 0.18:
        return {
            "reflection_notes": [f"fast_path_selected:{top_action['action_type']}"],
            "llm_raw_reflection": {"provider": "not_used", "reason": "confidence_fast_path"},
            "final_decision": {
                "summary": f"优先执行 {top_action['action_type']}",
                "selected_action_type": top_action["action_type"],
                "rationale": "当前最高置信动作优势明显，跳过额外反思以提升速度。",
                "priority_score": round(min(1.0, top_confidence + 0.08), 2),
                "risk_score": _estimate_risk(state["agent_context"]["role_type"], top_action["action_type"]),
                "confidence": top_confidence,
            },
        }
    return None


def _estimate_risk(role_type: str, action_type: str) -> float:
    if role_type == "suspect":
        return 0.74 if action_type in {"hide", "deny"} else 0.58
    if role_type == "official":
        return 0.48 if action_type in {"respond", "clarify"} else 0.62
    if role_type == "witness":
        return 0.4 if action_type == "speak" else 0.55
    return 0.45 if action_type in {"verify", "collect"} else 0.6
