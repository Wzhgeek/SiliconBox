from __future__ import annotations


def build_action_reason(role_type: str, action_type: str, round_no: int) -> str:
    mapping = {
        "investigator": "当前线索仍不完整，需要继续推进调查。",
        "witness": "基于当前压力，倾向提供有限信息。",
        "suspect": "为了降低风险，倾向采取防御性行动。",
        "official": "需要控制舆情并给出公开回应。",
        "opinion_leader": "需要影响叙事走向并放大关注。",
        "spreader": "倾向扩散当前最具传播性的内容。",
    }
    prefix = mapping.get(role_type, "基于当前局势采取下一步行动。")
    return f"{prefix} 第{round_no}轮优先执行 `{action_type}`。"


def build_plan_actions_prompt(agent_context: dict) -> str:
    return (
        "你是模拟引擎中的单个Agent决策器。"
        "请只基于给定上下文，从 action_space 中选择最多2个候选动作。"
        "不要解释，不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"candidate_actions":[{"action_type":"...","reason":"...","confidence":0.0,"expected_effects":["..."],"preconditions":["..."],"parameters":{},"target_entity_id":null,"target_event_id":null}]}。'
        "如果你无法稳定生成完整对象，允许退化为字符串数组，但优先返回对象数组。"
        "candidate_actions 中只能出现 action_space 内的动作，且最多 2 个。confidence 必须是 0 到 1 之间的小数。"
        f"\nagent_context={agent_context}"
    )


def build_reflection_prompt(agent_context: dict, candidate_actions: list[dict]) -> str:
    return (
        "你是模拟引擎中的动作反思器。"
        "请根据候选动作选择优先动作，并给出简短决策理由、优先级评分和风险评分。"
        "不要解释，不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"summary":"...","selected_action_type":"...","rationale":"...","priority_score":0.0,"risk_score":0.0,"confidence":0.0,"notes":["..."]}。'
        "selected_action_type 必须来自 candidate_actions。priority_score、risk_score、confidence 都必须是 0 到 1 之间的小数。"
        f"\nagent_context={agent_context}"
        f"\ncandidate_actions={candidate_actions}"
    )
