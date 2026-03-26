from __future__ import annotations


def build_action_reason(role_type: str, action_type: str, round_no: int) -> str:
    mapping = {
        "investigator": "当前目标是缩小嫌疑范围并推进证据闭环。",
        "witness": "需要在自我保护和提供证词之间做权衡。",
        "suspect": "需要管理暴露风险并防止隐藏事实被完整拼接。",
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
        "persona.private_truth 只代表当前角色自己知道的私有事实，其他角色并不知道。你必须利用这部分私有信息做决策，但除非行动本身选择暴露，否则不要直接泄露它。"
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
        "请根据候选动作选择优先动作，并给出简短决策理由、优先级评分、风险评分，以及一句适合在对话中说出的发言。"
        "如果 persona.private_truth 存在，你需要把它视为角色的私有真实动机来源，但不要在输出中直接泄露隐藏事实。"
        "不要解释，不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"summary":"...","selected_action_type":"...","rationale":"...","priority_score":0.0,"risk_score":0.0,"confidence":0.0,"utterance":"...","information_share":["..."],"notes":["..."]}。'
        "selected_action_type 必须来自 candidate_actions。priority_score、risk_score、confidence 都必须是 0 到 1 之间的小数。"
        f"\nagent_context={agent_context}"
        f"\ncandidate_actions={candidate_actions}"
    )


def build_combined_decision_prompt(agent_context: dict) -> str:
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
        "请在一次输出中完成候选动作生成和优先动作选择。"
        "你必须只从 action_space 中选择最多2个候选动作，并基于当前演化后的关系图谱、最近事件、记忆和角色目标决定优先动作。"
        "persona.private_truth 只属于当前角色自己。你必须据此建模角色行为，但除非动作本身要求暴露，否则不要直接公开隐藏事实。"
        "同时请给出一句适合本轮交流场景的发言 utterance，以及本轮会主动分享的信息点 information_share。"
        "不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"candidate_actions":[{"action_type":"...","reason":"...","confidence":0.0,"expected_effects":["..."],"preconditions":["..."],"parameters":{},"target_entity_id":null,"target_event_id":null}],'
        '"summary":"...","selected_action_type":"...","rationale":"...","priority_score":0.0,"risk_score":0.0,"confidence":0.0,"utterance":"...","information_share":["..."],"notes":["..."]}。'
        "selected_action_type 必须来自 candidate_actions，所有评分必须在 0 到 1 之间。"
        f"\nagent_context={prompt_context}"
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


def build_extraction_prompt(scenario_type: str, documents: list[dict]) -> str:
    prompt_docs = [
        {
            "name": item.get("name"),
            "file_type": item.get("file_type"),
            "content_text": (item.get("content_text") or "")[:8000],
            "meta_json": item.get("meta_json") or {},
        }
        for item in documents[:6]
    ]
    return (
        "你是结构化信息抽取器。"
        "请基于输入文档，为模拟系统抽取实体、关系和时间线事件。"
        "不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"entities":[{"entity_type":"...","name":"...","summary":"...","description":"...","attrs_json":{},"confidence_score":0.0}],'
        '"relationships":[{"from_name":"...","to_name":"...","relation_type":"...","weight":0.0,"attrs_json":{}}],'
        '"timeline_events":[{"event_type":"...","title":"...","description":"...","happened_at_label":"...","importance_score":0.0,"related_entity_names":["..."],"payload_json":{}}],'
        '"meta":{"provider":"llm"}}。'
        "实体名、关系和事件必须来自文本，不要编造。confidence_score、weight、importance_score 必须在 0 到 1 之间。"
        f"\nscenario_type={scenario_type}"
        f"\ndocuments={prompt_docs}"
    )


def build_report_builder_prompt(
    *,
    project: dict,
    run: dict,
    round_summaries: list[dict],
    key_events: list[dict],
    agent_analysis: list[dict],
    graph_summary: dict,
    branch_count: int,
    intervention_count: int,
) -> str:
    return (
        "你是 Silicon Sandbox 的分析报告撰写器。"
        "请基于给定模拟结果生成结构化分析摘要。"
        "优先压缩、归纳、提炼，不要复述全部明细。"
        "不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"headline":"...",'
        '"latest_round_summary":{},'
        '"key_turning_points":[{"round_no":1,"event_code":"...","title":"...","description":"..."}],'
        '"agent_analysis":[{"agent_id":"...","summary":"...","selected_action_type":"...","rationale":"...","priority_score":0.0,"risk_score":0.0}],'
        '"risks_uncertainties":{"latest_risks":[0.0],"notes":["..."]}}。'
        "内容必须基于提供的数据，不要虚构不存在的轮次、事件或角色。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\nround_summaries={round_summaries[:4]}"
        f"\nkey_events={key_events[:6]}"
        f"\nagent_analysis={agent_analysis[:6]}"
        f"\ngraph_summary={graph_summary}"
        f"\nbranch_count={branch_count}"
        f"\nintervention_count={intervention_count}"
    )


def build_report_executive_prompt(
    *,
    project: dict,
    run: dict,
    round_summaries: list[dict],
    key_events: list[dict],
    graph_summary: dict,
) -> str:
    return (
        "你是 Silicon Sandbox 的快速报告摘要器。"
        "请基于给定模拟结果生成一个极简 JSON 对象。"
        "不要输出 Markdown，不要输出代码块，不要复述全部细节。"
        '只返回 {"headline":"...","summary":"...","risk_notes":["..."]}。'
        "headline 控制在 40 字以内，summary 控制在 120 字以内，risk_notes 最多 3 条。"
        "内容必须严格基于输入，不要虚构。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\nround_summaries={round_summaries[:2]}"
        f"\nkey_events={key_events[:3]}"
        f"\ngraph_summary={graph_summary}"
    )
