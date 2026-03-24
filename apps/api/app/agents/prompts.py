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
    observation = agent_context.get("observation", {})
    prompt_context = {
        **agent_context,
        "observation": {
            "round_no": observation.get("round_no"),
            "visible_events": observation.get("visible_events", [])[-4:],
            "known_entities": observation.get("known_entities", [])[:6],
            "known_relations": observation.get("known_relations", [])[:8],
            "graph_neighbors": observation.get("graph_neighbors", [])[:6],
            "local_metrics": observation.get("local_metrics", {}),
            "intervention_hints": observation.get("intervention_hints", []),
        },
    }
    return (
        "你是模拟引擎中的单个Agent决策器。"
        "请只基于给定上下文，从 action_space 中选择最多2个候选动作。"
        "上下文中的 known_relations、graph_neighbors 和 visible_events 代表当前轮已经演化后的关系图谱和新信息，你必须据此判断下一步行动。"
        "不要解释，不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"candidate_actions":[{"action_type":"...","reason":"...","confidence":0.0,"expected_effects":["..."],"preconditions":["..."],"parameters":{},"target_entity_id":null,"target_event_id":null}]}。'
        "如果你无法稳定生成完整对象，允许退化为字符串数组，但优先返回对象数组。"
        "candidate_actions 中只能出现 action_space 内的动作，且最多 2 个。confidence 必须是 0 到 1 之间的小数。"
        f"\nagent_context={prompt_context}"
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


def build_graph_judge_prompt(graph_snapshot: dict, accepted_actions: list[dict], events: list[dict]) -> str:
    prompt_context = {
        "graph_snapshot": {
            "nodes": graph_snapshot.get("nodes", [])[:12],
            "edges": graph_snapshot.get("edges", [])[:16],
        },
        "accepted_actions": accepted_actions[:10],
        "events": events[:10],
    }
    return (
        "你是多智能体模拟中的客观图谱裁决器。"
        "你的职责不是扮演角色，而是根据本轮已经发生的动作和事件，判断是否应该客观地新增节点、新增边或更新已有边。"
        "只有在信息足够时才允许形成图谱更新；证据不足时应写入 rejected_updates。"
        "不要输出 Markdown，不要解释，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"new_nodes":[{"label":"...","node_type":"...","attrs":{}}],"new_edges":[{"source":"...","target":"...","edge_type":"...","weight":0.0,"attrs":{}}],"updated_edges":[{"source":"...","target":"...","edge_type":"...","weight":0.0,"attrs":{}}],"rejected_updates":[{"reason":"...","action_type":"..."}],"notes":["..."]}。'
        "如果不应新增或更新图谱，也必须返回空数组而不是省略字段。"
        "new_edges 和 updated_edges 的 source/target 必须引用已有节点 id，或者引用本次 new_nodes 中将被创建的新节点。"
        f"\njudge_context={prompt_context}"
    )
