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
    # 用更自然语言描述，避免在图谱/事件标题里出现“执行第X轮”的机械文本
    return f"{prefix} 我倾向优先采取“{action_type}”，并补充更多可验证的细节与假设。"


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
        "你的输出必须包含足够多的自然语言细节（可包含不确定性与假设），以便后续抽取新的实体、关系、动机与证据线索。"
        "reason 建议 2-5 句，包含：你观察到的关键事实/线索、你对人物关系的推断（可用“可能/倾向于/不排除”），以及下一步你想验证什么。"
        "utterance/information_share 若可生成，请尽量输出包含真实人名/称谓/关系的自然语言。"
        "若 local_metrics.exploration_mode=true 或 stagnation_rounds>0，请优先避免重复 memory_trace.selected_action，至少给出一个不同动作并说明新增验证假设。"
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
        "请根据候选动作选择优先动作，并给出决策理由、优先级评分、风险评分。"
        "summary/rationale 可以更长（各 2-5 句），允许写出你对人物关系与动机的推断（含不确定性），并点出可能的新实体/关系线索。"
        "utterance 必须是自然语言台词，尽量包含具体人名/称谓/组织/地点/物品等可抽取信息；information_share 输出 3-8 条短句（允许假设与置信度）。"
        "如果 persona.private_truth 存在，你需要把它视为角色的私有真实动机来源，但不要在输出中直接泄露隐藏事实。"
        "若 local_metrics.exploration_mode=true 或 stagnation_rounds>0，优先选择与上一轮不同的动作，并在 rationale 中显式说明这次尝试要验证的新增线索。"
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
        "同时请给出一句适合本轮交流场景的发言 utterance（尽量具体、包含人名/关系/事实点），以及本轮会主动分享的信息点 information_share（3-8 条，允许包含假设与置信度表述）。"
        "你的输出必须包含足够多的自然语言细节（可包含不确定性与假设），以便后续抽取新的实体、关系、动机与证据线索。"
        "若 local_metrics.exploration_mode=true 或 stagnation_rounds>0，请避免重复 memory_trace.selected_action，至少输出一个探索型动作并写清要验证的新假设。"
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
            "nodes": graph_snapshot.get("nodes", [])[:28],
            "edges": graph_snapshot.get("edges", [])[:40],
        },
        "accepted_actions": accepted_actions[:14],
        "events": events[:14],
    }
    return (
        "你是多智能体模拟中的客观图谱裁决器。"
        "你的职责不是扮演角色，而是根据本轮已经发生的动作和事件，判断是否应该客观地新增节点、新增边或更新已有边。"
        "只有在信息足够时才允许形成图谱更新；证据不足时应写入 rejected_updates。"
        "edge_type 应尽量使用自然语言关系类型（例如：同学/上司/债主/同伙/亲属/上下级/交易/债务/雇佣/合作/冲突/包庇/威胁/提供证词/掌握把柄）。"
        "new_nodes 的 label 应尽量是可读的实体/线索名（例如：林某、张某、赵某、某公司、某地点、某证据），避免生成类似 collect_round_xxx 这样的机械标签。"
        "如果是推测关系，请在 attrs 中写入 hypothesis=true 和置信度（confidence 0-1），并在 notes 说明依据来自哪条事件/对话。"
        "不要输出 Markdown，不要解释，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"new_nodes":[{"label":"...","node_type":"...","attrs":{}}],"new_edges":[{"source":"...","target":"...","edge_type":"...","weight":0.0,"attrs":{}}],"updated_edges":[{"source":"...","target":"...","edge_type":"...","weight":0.0,"attrs":{}}],"rejected_updates":[{"reason":"...","action_type":"..."}],"notes":["..."]}。'
        "如果不应新增或更新图谱，也必须返回空数组而不是省略字段。"
        "new_edges 和 updated_edges 的 source/target 必须引用已有节点 id，或者引用本次 new_nodes 中将被创建的新节点。"
        f"\njudge_context={prompt_context}"
    )


def build_extraction_prompt(
    scenario_type: str,
    documents: list[dict],
    *,
    batch_max_entities: int,
    batch_max_relationships: int,
    batch_max_timeline_events: int,
) -> str:
    prompt_docs = [
        {
            "name": item.get("name"),
            "file_type": item.get("file_type"),
            "content_text": (item.get("content_text") or "")[:6000],
            "meta_json": item.get("meta_json") or {},
        }
        for item in documents[:6]
    ]
    tl_note = (
        f"本批次时间线事件最多 {batch_max_timeline_events} 条；若上限为 0 则 timeline_events 输出 []。"
        if batch_max_timeline_events > 0
        else "本批次不要输出时间线事件：timeline_events 必须为 []。"
    )
    return (
        "你是结构化信息抽取器。"
        "请基于输入文档，为模拟系统抽取实体、关系和时间线事件。"
        "优先抽取对因果与人物网络最关键的信息；输出务必精炼以控制长度。"
        "entity_type 必须全小写，且只能是：person、org、place、event、evidence、resource（禁止 Person、PERSON 等）。人物一律 person，机构 org，地点 place，案件节点事件 event，物证/线索 evidence，其它实体 resource。"
        "relation_type 必须全小写，且只能从以下九选一：knows、supports、opposes、participates_in、located_at、caused_by、owns、suggests、conflicts_with。"
        f"【硬性上限·本批次】entities 至多 {batch_max_entities} 条；relationships 至多 {batch_max_relationships} 条。{tl_note}"
        "同名实体合并为一条；关系两端 name 必须对应你已输出的实体 name。"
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


def build_graph_only_extraction_prompt(
    scenario_type: str,
    documents: list[dict],
    *,
    batch_max_entities: int,
    batch_max_relationships: int,
) -> str:
    prompt_docs = [
        {
            "name": item.get("name"),
            "file_type": item.get("file_type"),
            "content_text": (item.get("content_text") or "")[:6000],
            "meta_json": item.get("meta_json") or {},
        }
        for item in documents[:6]
    ]
    return (
        "你是结构化信息抽取器（图谱专精子任务）。你只负责实体与关系，不输出时间线。"
        "请基于输入文档抽取对因果与人物网络最关键的信息；输出务必精炼。"
        "entity_type 必须全小写，且只能是：person、org、place、event、evidence、resource。"
        "relation_type 必须全小写，且只能从以下九选一：knows、supports、opposes、participates_in、located_at、caused_by、owns、suggests、conflicts_with。"
        f"【硬性上限·本批次】entities 至多 {batch_max_entities} 条；relationships 至多 {batch_max_relationships} 条。"
        "同名实体合并为一条；关系两端 name 必须对应你已输出的实体 name。"
        "不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"entities":[{"entity_type":"...","name":"...","summary":"...","description":"...","attrs_json":{},"confidence_score":0.0}],'
        '"relationships":[{"from_name":"...","to_name":"...","relation_type":"...","weight":0.0,"attrs_json":{}}],'
        '"meta":{"provider":"llm"}}。'
        "实体名与关系必须来自文本，不要编造。"
        f"\nscenario_type={scenario_type}"
        f"\ndocuments={prompt_docs}"
    )


def build_timeline_extraction_prompt(
    scenario_type: str,
    documents: list[dict],
    *,
    max_timeline_events: int,
) -> str:
    prompt_docs = [
        {
            "name": item.get("name"),
            "file_type": item.get("file_type"),
            "content_text": (item.get("content_text") or "")[:8000],
            "meta_json": item.get("meta_json") or {},
        }
        for item in documents[:12]
    ]
    return (
        "你是独立的时间线分析子智能体（与图谱抽取并行）。你只负责从材料中梳理关键时间顺序事件，不抽取实体网络。"
        "按事件发生顺序或因果重要性组织；每条事件需有清晰标题，可选 happened_at_label（原文日期/相对时间表述）。"
        "related_entity_names 填已在文中出现的实体名称（与图谱中的 name 尽量一致；无则 []）。"
        "event_type 可用简短英文或中文类型标签（如 discovery、conflict、meeting、death）；勿留空时用 general。"
        f"timeline_events 至多 {max_timeline_events} 条；按 importance_score 0-1 标注重要性。"
        "不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象："
        '{"timeline_events":[{"event_type":"...","title":"...","description":"...","happened_at_label":"...",'
        '"importance_score":0.0,"related_entity_names":["..."],"payload_json":{}}],"meta":{"provider":"llm"}}。'
        "不要编造文中不存在的事实。"
        f"\nscenario_type={scenario_type}"
        f"\ndocuments={prompt_docs}"
    )


def build_agent_initialization_prompt(
    *,
    scenario_type: str,
    template_snapshot: dict,
    entities_payload: list[dict],
    relationships_payload: list[dict],
    timeline_payload: list[dict],
    max_agents: int | None = None,
) -> str:
    limit_note = f"最多输出 {int(max_agents)} 个 agents。" if max_agents else "agents 数量按需要输出。"
    return (
        "你是多智能体沙箱的角色初始化器。根据已抽取的实体、关系与时间线，为适合参与模拟的实体定义角色与心理模型。"
        "规则："
        "1) 仅对应当作为智能体（agent）的实体输出；通常包括 person；舆情场景可包含关键 org。"
        "2) 每个 agents[].entity_id 必须严格等于输入 entities 中的 id（UUID 字符串），不得编造 id。"
        "3) role_type 简短英文蛇形或单词，长度不超过 64（如 investigator、witness、suspect、official、opinion_leader、spreader、"
        "coach、media、supporter、author、reviewer、area_chair、warlord、advisor、envoy 等，须与场景题材一致）。"
        "4) 仅当 scenario_type=case_reasoning 时：应指认一名 is_primary_perpetrator=true 的嫌疑人（在一名 suspect 上），"
        "并在其 hidden_facts 中写 1-3 条不得对外直说的核心事实（基于输入材料推理，勿天马行空）。"
        "对 world_cup_sim、peer_review、three_kingdoms、social_opinion 等：不要强行指认 is_primary_perpetrator，"
        "用 hidden_facts 写该角色在题材下的隐情或筹码即可，无则 is_primary_perpetrator 全为 false。"
        "5) goals、beliefs、traits、actions 为字符串数组，贴合该实体在材料中的立场与风险；role_directive 为一句中文行动原则。"
        "6) narrative_summary 用一句中文概括该角色当前叙事处境（可选）。"
        f"7) {limit_note}"
        "不要输出 Markdown，不要输出代码块。"
        '只返回 JSON：{"agents":[{"entity_id":"...","persona":{"role_type":"...",'
        '"role_directive":"...","goals":[],"beliefs":[],"traits":[],"actions":[],'
        '"is_primary_perpetrator":false,"hidden_facts":[],"narrative_summary":"..."}}],'
        '"meta":{}}。'
        f"\nscenario_type={scenario_type}"
        f"\nscenario_template={template_snapshot}"
        f"\nentities={entities_payload}"
        f"\nrelationships={relationships_payload}"
        f"\ntimeline={timeline_payload}"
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
        "你是 Silicon Sandbox 的快速报告撰写器。"
        "请基于给定模拟结果生成一份适合快速交付的简洁结构化报告。"
        "优先压缩、归纳、提炼，不要复述全部明细。"
        "不要输出 Markdown，不要输出代码块。"
        "只返回一个 JSON 对象，格式为："
        '{"headline":"...",'
        '"latest_round_summary":{},'
        '"key_turning_points":[{"round_no":1,"event_code":"...","title":"...","description":"..."}],'
        '"agent_analysis":[{"agent_id":"...","summary":"...","selected_action_type":"...","rationale":"...","priority_score":0.0,"risk_score":0.0}],'
        '"risks_uncertainties":{"latest_risks":[0.0],"notes":["..."]}}。'
        "headline 控制在 36 字以内；关键转折点最多 3 条；agent_analysis 最多 3 个角色；每条 summary/rationale/description 最好控制在 50 字以内。"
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


def build_report_round_overview_prompt(
    *,
    project: dict,
    run: dict,
    round_summaries: list[dict],
) -> str:
    return (
        "你是 Silicon Sandbox 的轮次综述撰写器。"
        "请把多轮演化过程压缩成结构化的轮次概览。"
        "不要输出 Markdown，不要输出代码块。"
        '只返回 {"overall_pattern":"...","rounds":[{"round_no":1,"summary":"...","information_gain_summary":"...","notable_interactions":["..."]}]}。'
        "summary 必须是自然语言摘要，控制在 60 字以内；information_gain_summary 说明这一轮新增了什么信息，控制在 40 字以内；notable_interactions 最多 2 条。"
        "只基于输入，不要虚构。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\nround_summaries={round_summaries[:3]}"
    )


def build_report_turning_points_prompt(
    *,
    project: dict,
    run: dict,
    round_summaries: list[dict],
    key_events: list[dict],
) -> str:
    return (
        "你是 Silicon Sandbox 的关键转折分析器。"
        "请从给定轮次摘要与事件中提炼 2 到 4 个最关键转折点。"
        "不要输出 Markdown，不要输出代码块。"
        '只返回 {"turning_points":[{"round_no":1,"event_code":"...","title":"...","description":"...","significance":"..."}]}。'
        "title、description、significance 都尽量控制在 40 字以内。significance 需要说明为什么它是转折点。只基于输入，不要虚构。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\nround_summaries={round_summaries[:3]}"
        f"\nkey_events={key_events[:4]}"
    )


def build_report_agent_analysis_prompt(
    *,
    project: dict,
    run: dict,
    agent_analysis: list[dict],
) -> str:
    return (
        "你是 Silicon Sandbox 的角色分析器。"
        "请对最关键的角色给出结构化分析。"
        "不要输出 Markdown，不要输出代码块。"
        '只返回 {"agents":[{"agent_id":"...","display_name":"...","role_type":"...","summary":"...","motivation":"...","influence":"...","selected_action_type":"...","risk_note":"..."}]}。'
        "最多输出 4 个角色。summary、motivation、influence、risk_note 都尽量控制在 40 字以内。只基于输入，不要虚构。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\nagent_analysis={agent_analysis[:4]}"
    )


def build_report_graph_evolution_prompt(
    *,
    project: dict,
    run: dict,
    graph_summary: dict,
    round_summaries: list[dict],
) -> str:
    return (
        "你是 Silicon Sandbox 的图谱演化分析器。"
        "请解释关系图谱如何变化，以及这些变化意味着什么。"
        "不要输出 Markdown，不要输出代码块。"
        '只返回 {"summary":"...","node_change_summary":"...","edge_change_summary":"...","key_patterns":["..."]}。'
        "key_patterns 最多 6 条，用于概括关系网络和线索结构的关键模式。只基于输入，不要虚构。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\ngraph_summary={graph_summary}"
        f"\nround_summaries={round_summaries[:4]}"
    )


def build_report_interaction_analysis_prompt(
    *,
    project: dict,
    run: dict,
    round_summaries: list[dict],
) -> str:
    return (
        "你是 Silicon Sandbox 的交互分析器。"
        "请从 transcript 与 interaction_summary 中提炼最关键的交流、博弈和信息传播。"
        "不要输出 Markdown，不要输出代码块。"
        '只返回 {"summary":"...","notable_sessions":[{"round_no":1,"session_type":"...","summary":"...","implications":"..."}]}。'
        "notable_sessions 最多 8 条，implications 说明这段交互如何影响后续局势。只基于输入，不要虚构。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\nround_summaries={round_summaries[:6]}"
    )


def build_report_intervention_branch_prompt(
    *,
    project: dict,
    run: dict,
    branches: list[dict],
    interventions: list[dict],
) -> str:
    return (
        "你是 Silicon Sandbox 的分支与干预分析器。"
        "请总结干预和分支对本次模拟的影响。"
        "不要输出 Markdown，不要输出代码块。"
        '只返回 {"summary":"...","implications":["..."]}。'
        "implications 最多 6 条，只基于输入，不要虚构。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\nbranches={branches[:6]}"
        f"\ninterventions={interventions[:6]}"
    )


def build_report_risks_prompt(
    *,
    project: dict,
    run: dict,
    round_summaries: list[dict],
    agent_analysis: list[dict],
    graph_summary: dict,
) -> str:
    return (
        "你是 Silicon Sandbox 的风险与不确定性分析器。"
        "请总结当前演化结果中的主要风险、剩余不确定性以及下一步最值得继续追问的问题。"
        "不要输出 Markdown，不要输出代码块。"
        '只返回 {"top_risks":["..."],"uncertainties":["..."],"next_questions":["..."]}。'
        "每个数组最多 6 条，只基于输入，不要虚构。"
        f"\nproject={project}"
        f"\nrun={run}"
        f"\nround_summaries={round_summaries[:4]}"
        f"\nagent_analysis={agent_analysis[:6]}"
        f"\ngraph_summary={graph_summary}"
    )
