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


def build_plan_actions_prompt(agent_context: dict, observation_summary: dict | None = None) -> str:
    observation = agent_context.get("observation", {})
    persona = agent_context.get("persona_json", {})
    if isinstance(persona, dict):
        display_name = str(persona.get("display_name") or persona.get("entity_name") or agent_context.get("agent_id", "你") or "").strip()
    else:
        display_name = str(agent_context.get("agent_id", "你") or "").strip()
    role_type = str(agent_context.get("role_type", "角色") or "")
    memory = agent_context.get("memory_trace", {})
    prompt_context = {
        **agent_context,
        "observation": {
            "round_no": observation.get("round_no"),
            "visible_events": observation.get("visible_events", [])[-3:],
            "known_entities": observation.get("known_entities", [])[:4],
            "known_relations": observation.get("known_relations", [])[:5],
            "graph_neighbors": observation.get("graph_neighbors", [])[:4],
            "local_metrics": observation.get("local_metrics", {}),
            "intervention_hints": observation.get("intervention_hints", []),
            "evidence_map": observation.get("evidence_map", {}),
        },
    }
    # Include the agent's own history so it can avoid repeating itself
    if memory:
        prompt_context["memory_trace"] = {
            "last_actions": list(memory.get("last_actions", []))[-5:],
            "decision_history": list(memory.get("decision_history", []))[-5:],
        }
    evidence_hint = ""
    if observation_summary:
        synopsis = observation_summary.get("evidence_synopsis", [])
        if synopsis:
            evidence_hint = f"累计证据简况（嫌疑分数变化趋势）: {', '.join(synopsis)}。请据此调整你的提问和指控目标。"
        tension = observation_summary.get("tension_trend", "")
        investigation = observation_summary.get("investigation_status", "")
        if tension or investigation:
            evidence_hint += f" 局势紧张度: {tension or '未知'}，调查阶段: {investigation or '未知'}。"
        action_pattern = observation_summary.get("action_pattern", "")
        if action_pattern and action_pattern != "balanced":
            evidence_hint += f" 你的行为模式: {action_pattern}。"

    return (
        f"你是{display_name}，当前处境中的{role_type}。现在局势正在发展，你必须基于自己的身份、目标和掌握的线索做出判断。"
        f"你不是在执行程序任务——你就是在情境中，需要做出真实可信的抉择。"
        "请从 action_space 中选择最多2个你认为最合理的候选动作。"
        "你已经掌握的信息（known_relations、graph_neighbors、visible_events）都是本轮已演化的事实，要充分利用。"
        "你的 persona.private_truth 是你心底知道的秘密，别人并不知道。你可以用它来指导决策，但除非行动本身需要暴露，否则不要直接说出来。"
        "reason 请写 2-5 句：先说你注意到了什么关键信息，再分析人物之间的关系（可以用「可能/倾向/不排除」），最后说下一步想验证什么。"
        "utterance/information_share 如果有，请尽量包含具体人名、关系和细节——越真实越好。"
        "注意你的 action_space 可能已被调整以避免同一动作重复多轮，请优先关注你之前没做过的动作。"
        "如果当前局势陷入停滞（exploration_mode=true 或 stagnation_rounds>0），请避免重复上一轮的动作，尝试一个新的方向并说明理由。"
        f"{evidence_hint}"
        "直接输出 JSON，不需要额外解释。格式："
        '{"candidate_actions":[{"action_type":"...","reason":"...","confidence":0.0,"expected_effects":["..."],"preconditions":["..."],"parameters":{},"target_entity_id":null,"target_event_id":null}]}。'
        "action_type 只从 action_space 中选。最多 2 个。confidence 在 0 到 1 之间。"
        f"\nagent_context={prompt_context}"
    )


def build_reflection_prompt(agent_context: dict, candidate_actions: list[dict]) -> str:
    persona = agent_context.get("persona_json", {})
    if isinstance(persona, dict):
        display_name = str(persona.get("display_name") or persona.get("entity_name") or agent_context.get("agent_id", "你") or "").strip()
    else:
        display_name = str(agent_context.get("agent_id", "你") or "").strip()
    role_type = str(agent_context.get("role_type", "角色") or "")
    return (
        f"你是{display_name}，{role_type}。请从候选动作中选出最符合你当前立场的行动，并给出你的思考过程。"
        "summary 写一句你的整体判断。rationale 写 2-5 句：你对当前局势的理解、对其他角色的推测、以及为什么要选这个行动。"
        "utterance 请用第一人称写你会说的话——自然、具体，像是你真的在对某人说话。可以包含具体人名、关系、事实引用。"
        "information_share 输出 3-8 条你会主动分享的信息点。可以包含推测，用 confidence 表示确定程度。"
        "如果你有私有信息（persona.private_truth），用它来塑造你的动机，但不要在 utterance 中直接泄露不该说的秘密。"
        "如果局势陷入停滞（exploration_mode=true 或 stagnation_rounds>0），优先选与上一轮不同的动作，并在 rationale 中写明这次要验证什么新线索。"
        "直接输出 JSON，不需要额外解释。格式："
        '{"summary":"...","selected_action_type":"...","rationale":"...","priority_score":0.0,"risk_score":0.0,"confidence":0.0,"utterance":"...","information_share":["..."],"notes":["..."]}。'
        "selected_action_type 必须来自 candidate_actions。priority_score、risk_score、confidence 都必须在 0 到 1 之间。"
        f"\nagent_context={agent_context}"
        f"\ncandidate_actions={candidate_actions}"
    )


def build_combined_decision_prompt(agent_context: dict) -> str:
    observation = agent_context.get("observation", {})
    persona = agent_context.get("persona_json", {})
    if isinstance(persona, dict):
        display_name = str(persona.get("display_name") or persona.get("entity_name") or agent_context.get("agent_id", "你") or "").strip()
    else:
        display_name = str(agent_context.get("agent_id", "你") or "").strip()
    role_type = str(agent_context.get("role_type", "角色") or "")
    memory = agent_context.get("memory_trace", {})
    prompt_context = {
        **agent_context,
        "observation": {
            "round_no": observation.get("round_no"),
            "visible_events": observation.get("visible_events", [])[-3:],
            "known_entities": observation.get("known_entities", [])[:4],
            "known_relations": observation.get("known_relations", [])[:5],
            "graph_neighbors": observation.get("graph_neighbors", [])[:4],
            "local_metrics": observation.get("local_metrics", {}),
            "intervention_hints": observation.get("intervention_hints", []),
            "evidence_map": observation.get("evidence_map", {}),
        },
    }
    if memory:
        prompt_context["memory_trace"] = {
            "last_actions": list(memory.get("last_actions", []))[-5:],
            "decision_history": list(memory.get("decision_history", []))[-5:],
        }
    return (
        f"你是{display_name}，{role_type}。请在一步之内完成两件事：先考虑你的候选行动，再从其中选出你最终要做的行动。"
        f"你不是在执行程序——你就在情境中，请像真实人物一样思考。"
        "从 action_space 中选择最多2个候选动作。然后基于当前局势、图谱关系、最新事件和 evidence_map 中的累积证据记录，决定优先执行哪个。"
        "evidence_map 记录了各实体的嫌疑分数(suspicion_score)、被指控次数(accusation_count)、辩护(defense_count)和物证关联(physical_evidence_count)——这些数据在你做决策时可作为关键依据。"
        "persona.private_truth 是你的秘密，用它来塑造动机，但不要公开发泄。"
        "utterance 请用第一人称写一句你会说的话——自然、具体，包含人名或关系更好。"
        "information_share 输出 3-8 条你本轮会分享的信息点。可以包含推测，用 confidence 表达确定程度。"
        "reason/rationale 建议各 2-5 句，写出你的观察、推理和不确定之处。这有助于后续抽取新线索。"
        "注意查看 memory_trace.decision_history，了解你之前已经说过的观点和做过的动作，避免重复。"
        "如果局势陷入停滞（exploration_mode=true 或 stagnation_rounds>0），避免重复上一轮动作，尝试探索型行动。"
        "直接输出 JSON，不需要额外解释。格式："
        '{"candidate_actions":[{"action_type":"...","reason":"...","confidence":0.0,"expected_effects":["..."],"preconditions":["..."],"parameters":{},"target_entity_id":null,"target_event_id":null}],'
        '"summary":"...","selected_action_type":"...","rationale":"...","priority_score":0.0,"risk_score":0.0,"confidence":0.0,"utterance":"...","information_share":["..."],"notes":["..."]}。'
        "selected_action_type 必须来自 candidate_actions，所有评分在 0 到 1 之间。"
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
        "你是一个敏锐的观察者，审视这场多智能体模拟中发生的事件和互动。"
        "请判断：基于本轮已经发生的动作和事件，图谱中应该新增哪些节点、边，或者更新哪些已有的边？"
        "edge_type 尽量用自然的人类语言来描述关系（例如：同学/上司/债主/同伙/亲属/交易/合作/冲突/包庇/威胁/提供证词/掌握把柄）。"
        "new_nodes 的 label 要像人能读懂的名字（例如「林某的账本」「张某的不在场证明」「匿名举报信」），不要用 collect_round_xxx 这样的机械名。"
        "如果是推测性的关系，请在 attrs 中写 hypothesis=true 并用 confidence 0-1 标注置信度。"
        "只有在信息足够时才形成图谱更新；证据不足时写入 rejected_updates 说明原因。"
        "直接输出 JSON，不需要额外解释。格式："
        '{"new_nodes":[{"label":"...","node_type":"...","attrs":{}}],"new_edges":[{"source":"...","target":"...","edge_type":"...","weight":0.0,"attrs":{}}],"updated_edges":[{"source":"...","target":"...","edge_type":"...","weight":0.0,"attrs":{}}],"rejected_updates":[{"reason":"...","action_type":"..."}],"notes":["..."]}。'
        "如果不应新增或更新图谱，也必须返回空数组而不是省略字段。"
        "new_edges 和 updated_edges 的 source/target 必须引用已有节点 id，或者引用本次 new_nodes 中创建的新节点 id。"
        f"\njudge_context={prompt_context}"
    )


_PLOT_DEVELOPMENT_SCENARIO_HINTS: dict[str, str] = {
    "case_reasoning": (
        "这是一个案件推理场景。你可以引入新的物证、新证人、法医报告、"
        "通讯记录、监控视频、财务流水等与案情相关的突破性线索。"
        "所有线索必须与已存在的嫌疑人、证人、调查员等实体和案件事实一致。"
        "\n\n"
    ),
    "social_opinion": (
        "这是一个社会舆情场景。你可以引入新的媒体报道、内部文件泄露、"
        "官方声明、第三方调查报告等改变舆论走向的外部事件。"
        "\n\n"
    ),
    "world_cup_sim": (
        "这是一个世界杯叙事场景。你可以引入赛前突发新闻、球员伤病更新、"
        "教练组内部消息、媒体爆料等推动叙事发展的外部事件。"
        "\n\n"
    ),
    "peer_review": (
        "这是一个同行评审场景。你可以引入新的审稿意见、领域主席的中间裁决、"
        "作者的新实验数据或补充分析等打破评审僵局的外部事件。"
        "\n\n"
    ),
    "three_kingdoms": (
        "这是一个三国演义叙事场景。你可以引入军情急报、密使来投、"
        "内应传信、天象异变等推动演义发展的外部事件。"
        "\n\n"
    ),
}


def build_plot_development_prompt(
    *,
    graph_snapshot: dict,
    stagnation_rounds: int,
    recent_events: list[dict],
    round_no: int,
    scenario_type: str,
) -> str:
    """Build prompt for the plot development engine to generate breakthrough events."""
    nodes = graph_snapshot.get("nodes", [])
    edges = graph_snapshot.get("edges", [])

    # Entity list: only name + type, no summary/attrs to avoid leaking case-internal facts
    entity_lines: list[str] = []
    for node in nodes:
        label = node.get("label", "")
        ntype = node.get("type", node.get("node_type", ""))
        entity_lines.append(f"  - {label}（{ntype}）")

    # Relationship list: show all, cap at a high limit with explicit note
    edge_lines: list[str] = []
    node_label_by_id: dict[str, str] = {}
    for n in nodes:
        node_label_by_id[str(n.get("id", ""))] = str(n.get("label", ""))
    for edge in edges:
        src_label = node_label_by_id.get(str(edge.get("source", "")), str(edge.get("source", "")))
        tgt_label = node_label_by_id.get(str(edge.get("target", "")), str(edge.get("target", "")))
        etype = edge.get("type", edge.get("edge_type", ""))
        edge_lines.append(f"  - {src_label} → {tgt_label} : {etype}")
    if len(edge_lines) > 60:
        edge_lines = edge_lines[:58]
        edge_lines.append(f"  ...（共 {len(edges)} 条关系，此处仅显示前 58 条）")

    recent_titles = [
        item.get("title", "") for item in (recent_events or [])[-3:]
    ]
    scenario_hint = _PLOT_DEVELOPMENT_SCENARIO_HINTS.get(scenario_type, "")

    return (
        "你是模拟中的情节推进器。当前多智能体模拟已经连续停滞 "
        f"{stagnation_rounds} 轮——Agent 们在循环重复、互相指控，没有新信息进入系统。"
        "\n\n"
        "请生成 1-3 个外部情节推进事件来打破僵局。这些事件必须引入全新信息，"
        "使智能体看到之前不知道的线索，从而产生新的推理方向和行动选择。"
        "\n\n"
        f"{scenario_hint}"
        "事件类型参考（不限于此）："
        "\n- 新证人出现并提供了此前无人知晓的证词"
        "\n- 新物证被发现（如监控录像、DNA 报告、财务记录、信件等）"
        "\n- 新闻媒体披露了新的调查进展"
        "\n- 上级部门介入调查"
        "\n- 某个关键人物主动联系调查方"
        "\n- 此前隐藏的证据意外曝光"
        "\n\n"
        "【关键约束——必须严格遵守】"
        "\n1. 事件必须引入全新信息，不能只是已有线索的重复"
        "\n2. 事件可以引入全新实体（如新证人、新证据），但不得与已列出的实体和关系发生矛盾"
        "\n3. 不能否定或推翻已有关系中的既定事实"
        "\n4. 【禁止开天眼】下方实体列表只包含名字和公开角色类型（如嫌疑人/证人/调查员），不含案情内情。"
        "你所生成的外部事件中的信息必须来自该事件中人的正常感知渠道——"
        "一个新证人不可能知道谁是主要嫌疑人，一份匿名举报信不可能包含只有内部调查人员才知道的细节。"
        "\n5. importance_score 在 0-1 之间，表示该事件对案情推进的重要性"
        "\n6. 每个事件需有简短的 title 和详细的 description"
        "\n7. rationale 说明你为什么选这些事件——它们如何打破当前的停滞状态"
        "\n\n"
        "当前已有实体（名称 | 公开角色类型）："
        f"\n{chr(10).join(entity_lines) if entity_lines else '  （无）'}"
        "\n\n"
        "当前已有关系（来源 → 目标 : 关系类型）："
        f"\n{chr(10).join(edge_lines) if edge_lines else '  （无）'}"
        "\n\n"
        "当前模拟状态："
        f"\n- 场景类型：{scenario_type}"
        f"\n- 当前轮次：第 {round_no} 轮"
        f"\n- 图谱节点总数：{len(nodes)}"
        f"\n- 图谱关系总数：{len(edges)}"
        f"\n- 连续停滞轮数：{stagnation_rounds}"
        f"\n- 最近 3 轮事件标题：{recent_titles}"
        "\n\n"
        "直接输出 JSON，不需要额外解释。格式："
        '{"events":[{"event_code":"plot_dev_001","title":"...","description":"...",'
        '"event_type":"external_clue","importance_score":0.85,"related_entity_ids":["<已知人物名称>"]}],'
        '"rationale":"..."}'
        "\nevent_code 以 plot_dev_ 开头接序号（plot_dev_001、plot_dev_002 等）。"
        "\nevent_type 可选：external_clue / new_witness / new_evidence / media_disclosure / external_intervention。"
        "\n【重要】related_entity_ids 必须填写至少一个已有实体的名称（非 ID）。事件必须能关联到已知人物或组织，否则无法出现在图谱中。使用上方「当前已有实体」列表中-后面的名称。"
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
        "请从以下文档中抽取出对理解人物关系和事件发展最关键的信息。"
        "重点关注：谁（人物）、在哪里（地点）、发生了什么（事件）、有什么关联（关系），以及关键物证或线索（证据/资源）。"
        "entity_type 用小写英文：person、org、place、event、evidence、resource。"
        "relation_type 用小写英文（可以不限于预设列表，选择最能描述实际关系的词，如 knows、supports、opposes、participates_in、located_at、caused_by、owns、suggests、conflicts_with、collaborates_with 等）。"
        f"【硬性上限·本批次】entities 至多 {batch_max_entities} 条；relationships 至多 {batch_max_relationships} 条。{tl_note}"
        "同名实体合并为一条；关系两端的 name 必须对应你已输出的实体 name。"
        "summary 写一句概括性描述，description 可以更详细。"
        "直接输出 JSON。格式："
        '{"entities":[{"entity_type":"...","name":"...","summary":"...","description":"...","attrs_json":{},"confidence_score":0.0}],'
        '"relationships":[{"from_name":"...","to_name":"...","relation_type":"...","weight":0.0,"attrs_json":{}}],'
        '"timeline_events":[{"event_type":"...","title":"...","description":"...","happened_at_label":"...","importance_score":0.0,"related_entity_names":["..."],"payload_json":{}}],'
        '"meta":{"provider":"llm"}}。'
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

def build_case_conclusion_prompt(
    *,
    events_summary: list[dict],
    graph_summary: dict,
    evidence_map: dict[str, dict],
    agent_states: list[dict],
    entity_names: dict[str, str],
) -> str:
    """Build a compact prompt for the LLM to produce a final case conclusion."""
    import json  # noqa: PLC0415

    # Compact entity names (one per line)
    name_lines = [f"  {k}={v}" for k, v in entity_names.items()
                  if not k.startswith("event:")]  # skip utterance nodes

    # Compact event log: keep key info only
    seen = set()
    event_lines = []
    for ev in events_summary:
        action = (ev.get("payload_json") or {}).get("selected_action_type", ev.get("action_type", "?"))
        role = (ev.get("payload_json") or {}).get("actor_role", "?")
        title = (ev.get("title") or "")[:80]
        rationale = ((ev.get("payload_json") or {}).get("decision_rationale", "") or "")[:100]
        key = f"{ev.get('round_no', '?')}_{role}_{action}_{title[:30]}"
        if key in seen:
            continue
        seen.add(key)
        event_lines.append(f"  R{ev.get('round_no', '?')} <{role}> {action}: {title} | {rationale}")

    # Per-suspect evidence section: structured claims + defenses + physical evidence
    suspect_sections = []
    person_entries = [(eid, p) for eid, p in evidence_map.items()
                      if p.get("suspicion_score", 0) > 0 or p.get("physical_evidence_list")]
    person_entries.sort(key=lambda x: -x[1].get("suspicion_score", 0))

    for eid, profile in person_entries:
        name = entity_names.get(eid, profile.get("entity_name", eid[:8]))
        lines = []
        # Summary line
        evidence_items = profile.get("physical_evidence_list", [])
        evidence_str = f" 物证{len(evidence_items)}件" if evidence_items else ""
        lines.append(
            f"  {name}: 嫌疑{profile.get('suspicion_score', 0):.2f} "
            f"被指控{profile.get('accusation_count', 0)}次 "
            f"动机{profile.get('motive_strength', 0):.2f}{evidence_str}"
        )
        # Physical evidence
        for ev in evidence_items:
            lines.append(f"    物证关联: {ev.get('label', '')} ({ev.get('edge_type', '?')})")
        # Specific claims (accusations, up to 5 most relevant)
        claims = profile.get("claims", [])
        for c in claims[:5]:
            lines.append(f"    R{c.get('round','?')} {c.get('source','?')}: {c.get('text','')[:120]}")
        # Defenses
        defenses = profile.get("defenses", [])
        for d in defenses[:3]:
            lines.append(f"    R{d.get('round','?')} 辩解: {d.get('text','')[:120]}")
        suspect_sections.append("\n".join(lines))

    # Compact relations (only person-relevant edges)
    edges = graph_summary.get("edges", [])
    person_ids = {eid for eid, _ in person_entries}
    relation_lines = []
    for e in edges[:20]:
        s = entity_names.get(e.get("source", ""), "")
        t = entity_names.get(e.get("target", ""), "")
        stype = e.get("source", "")
        ttype = e.get("target", "")
        # Only show relations involving person entities
        if stype in person_ids or ttype in person_ids:
            if s or t:
                relation_lines.append(f"  {s}-[{e.get('type', '?')}]->{t}")

    return (
        "你是案件推理专家。基于以下推演数据，推理谁是最可能的凶手。评估每个嫌疑人：\n"
        "1) 是否有**明确动机**？2) 是否有**作案时机**？3) 是否有**物证关联**？4) 辩解是否可信？\n"
        "输出JSON格式结论。不要虚构，只基于数据。\n\n"
        f"== 人物 ==\n" + "\n".join(name_lines)
        + f"\n\n== 事件（{len(events_summary)}条）==\n" + "\n".join(event_lines)
        + f"\n\n== 嫌疑人分析 ==\n" + "\n\n".join(suspect_sections)
        + f"\n\n== 关系 ==\n" + "\n".join(relation_lines)
        + "\n\nJSON格式: {\"prime_suspect\":{\"entity_id\":\"...\",\"entity_name\":\"...\","
        "\"suspicion_score\":0.85,\"motive\":\"...\",\"opportunity\":\"...\",\"evidence_summary\":\"...\"},"
        "\"alternative_suspects\":[...],\"method_of_crime\":\"...\",\"key_evidence_chain\":[\"...\"],"
        "\"timeline_of_events\":\"...\",\"confidence_level\":\"...\",\"executive_summary\":\"...\"}"
    )


def build_dialogue_response_prompt(
    *,
    target_name: str,
    target_role: str,
    target_goals: list[str],
    target_beliefs: list[str],
    private_truth: str,
    is_perpetrator: bool,
    actor_name: str,
    actor_role: str,
    actor_utterance: str,
    actor_action_type: str,
    actor_intent: str,
    dialogue_history: str | None = None,
) -> str:
    goals_text = "；".join(target_goals[:4]) if target_goals else "保持自身立场"
    beliefs_text = "；".join(target_beliefs[:4]) if target_beliefs else ""
    truth_section = ""
    if private_truth:
        truth_section = f"\n你掌握一条核心隐情：{private_truth}"
        if is_perpetrator:
            truth_section += "\n你是核心嫌疑人——你的回复必须保护自身、引导误判，但保持自然。"

    history_section = ""
    if dialogue_history:
        history_section = f"\n\n你在之前轮次的发言记录（请避免重复这些内容）：\n{dialogue_history}"

    return (
        f"你是{target_name}（{target_role}），正在被{actor_name}（{actor_role}）质询。\n"
        f"你的目标：{goals_text}\n"
        f"你的信念：{beliefs_text}\n"
        f"{truth_section}"
        f"{history_section}\n\n"
        f"对方刚才说：「{actor_utterance}」\n"
        f"对方的行为类型：{actor_action_type}，意图：{actor_intent}\n\n"
        f"请作为{target_name}给出一段自然、有信息量的回应（50-150字）。"
        f"回应应：\n"
        f"1. 请先查看你之前已经说过的话，不要重复相同的内容\n"
        f"2. 符合你的角色立场和目标\n"
        f"3. 可以透露新的细节或信息，或者对之前没被提及的方面展开\n"
        f"4. 不是泛泛的敷衍，而是有实质内容的\n"
        f"5. 可以包含1-2个你之前没提过的关键信息点\n\n"
        '输出JSON: {"response_text": "你的回应内容", "intent": "respond/deflect/conceal/inform", '
        '"information_revealed": ["透露的信息1"], "emotional_tone": "calm/nervous/defensive/confident"}'
    )


def build_dialogue_followup_prompt(
    *,
    actor_name: str,
    actor_role: str,
    actor_goals: list[str],
    target_name: str,
    target_role: str,
    actor_prior: str,
    target_response: str,
    action_type: str,
    dialogue_history: str | None = None,
) -> str:
    goals_text = "；".join(actor_goals[:4]) if actor_goals else "推进调查"

    history_section = ""
    if dialogue_history:
        history_section = f"\n你在之前轮次的追问记录（不要重复这些）：\n{dialogue_history}"

    return (
        f"你是{actor_name}（{actor_role}），正在进行{action_type}动作。\n"
        f"你的目标：{goals_text}\n"
        f"{history_section}\n\n"
        f"你之前说：「{actor_prior}」\n"
        f"对方{target_name}（{target_role}）回应：「{target_response}」\n\n"
        f"请给出一段简短的追问或反应（30-80字），可以：\n"
        f"- 追问对方话语中还没被深挖过的矛盾点\n"
        f"- 提出之前没问过的新问题\n"
        f"- 避免重复你之前已经问过的问题\n\n"
        '输出JSON: {"response_text": "你的追问内容", "intent": "probe/confirm/challenge/inform"}'
    )
