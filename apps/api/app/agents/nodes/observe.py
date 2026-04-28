from __future__ import annotations


_PROBE_ACTIONS = {"collect", "verify", "question", "cross_examine", "surveil", "investigate", "query"}
_DEFENSIVE_ACTIONS = {"hide", "deny", "withhold", "deflect", "mislead"}
_TARGETING_ACTIONS = {"accuse", "suspect", "confront", "counter_claim"}
_DISCLOSURE_ACTIONS = {"speak", "clarify", "respond", "corroborate"}


def _classify_action_type(action_type: str) -> str:
    if action_type in _PROBE_ACTIONS:
        return "probe"
    if action_type in _DEFENSIVE_ACTIONS:
        return "defend"
    if action_type in _TARGETING_ACTIONS:
        return "target"
    if action_type in _DISCLOSURE_ACTIONS:
        return "disclose"
    return "neutral"


def _infer_tension_trend(metrics: dict) -> str:
    tension = float(metrics.get("tension_level", 0.1))
    if tension > 0.6:
        return "high_and_rising"
    if tension > 0.35:
        return "moderate"
    return "low"


def _infer_investigation_progress(metrics: dict) -> str:
    progress = float(metrics.get("investigation_progress", 0))
    suspicion = float(metrics.get("suspicion_score", 0))
    if progress > 5 or suspicion > 0.6:
        return "advanced"
    if progress > 2 or suspicion > 0.3:
        return "making_progress"
    return "early_stage"


def _analyze_events(events: list[dict], memory_trace: dict) -> dict:
    event_types: dict[str, int] = {}
    entity_mentions: dict[str, int] = {}
    key_signals: list[str] = []
    for event in events:
        et = event.get("event_type") or event.get("title", "")[:20]
        event_types[et] = event_types.get(et, 0) + 1
        for eid in event.get("related_entity_ids", []):
            entity_mentions[eid] = entity_mentions.get(eid, 0) + 1
        title = (event.get("title") or "").lower()
        desc = (event.get("description") or "").lower()
        for keyword in ("发现", "暴露", "矛盾", "冲突", "嫌疑人", "证据", "线索", "隐藏", "否认"):
            if keyword in title or keyword in desc:
                key_signals.append(keyword)
                break
    sorted_entities = sorted(entity_mentions.items(), key=lambda x: x[1], reverse=True)[:5]
    most_mentioned = [eid for eid, _ in sorted_entities]
    return {
        "event_type_distribution": event_types,
        "most_mentioned_entities": most_mentioned,
        "key_signals": key_signals[:5],
    }


def _analyze_relations(relations: list[dict]) -> dict:
    conflict_count = 0
    trust_count = 0
    relation_type_counts: dict[str, int] = {}
    for rel in relations:
        rtype = rel.get("type", "")
        relation_type_counts[rtype] = relation_type_counts.get(rtype, 0) + 1
        if rtype in ("conflicts_with", "opposes", "pressure_up", "withholds_from"):
            conflict_count += 1
        elif rtype in ("informs", "trusts", "allies", "contacts"):
            trust_count += 1
    return {
        "conflict_relation_count": conflict_count,
        "cooperative_relation_count": trust_count,
        "relation_type_distribution": relation_type_counts,
    }


def observe(state: dict) -> dict:
    agent_context = state["agent_context"]
    observation = agent_context["observation"]
    memory_trace = agent_context.get("memory_trace", {})
    events = observation.get("visible_events", [])
    entities = observation.get("known_entities", [])
    relations = observation.get("known_relations", [])
    metrics = observation.get("local_metrics", {})
    evidence_map = observation.get("evidence_map", {})

    last_actions = memory_trace.get("last_actions", [])
    action_mix = {}
    for action in last_actions:
        at = action if isinstance(action, str) else action.get("action_type", "")
        cat = _classify_action_type(at)
        action_mix[cat] = action_mix.get(cat, 0) + 1

    event_analysis = _analyze_events(events, memory_trace)
    relation_analysis = _analyze_relations(relations)

    tension_trend = _infer_tension_trend(metrics)
    investigation_status = _infer_investigation_progress(metrics)

    evidence_synopsis: list[str] = []
    for entity_id, profile in evidence_map.items():
        if not isinstance(profile, dict):
            continue
        suspicion = float(profile.get("suspicion_score", 0))
        if suspicion > 0.3:
            name = profile.get("entity_name", entity_id[:12])
            evidence_synopsis.append(f"{name}(嫌疑{suspicion:.0%})")
    evidence_synopsis = evidence_synopsis[:5]

    known_entity_summaries: list[str] = []
    for entity in entities[:5]:
        if isinstance(entity, dict):
            label = entity.get("label", entity.get("id", ""))
            etype = entity.get("type", "")
            attrs = entity.get("attrs", {})
            if isinstance(attrs, dict):
                summary = attrs.get("summary", "")[:60]
                if summary:
                    known_entity_summaries.append(f"{label}({etype}): {summary}")
                else:
                    known_entity_summaries.append(f"{label}({etype})")

    action_pattern = "balanced"
    if action_mix.get("probe", 0) > action_mix.get("defend", 0) + 1:
        action_pattern = "aggressive_investigation"
    elif action_mix.get("defend", 0) > action_mix.get("probe", 0) + 1:
        action_pattern = "defensive"
    elif action_mix.get("target", 0) > 0:
        action_pattern = "targeted_accusation"

    summary = {
        "round_no": observation["round_no"],
        "visible_event_count": len(observation.get("visible_event_ids", [])),
        "known_entity_count": len(entities),
        "known_relation_count": len(relations),
        "graph_neighbor_count": len(observation.get("graph_neighbors", [])),
        "active_metrics": metrics,
        "intervention_active": bool(observation.get("intervention_hints")),
        "recent_action_memory": last_actions,
        "pressure_level": memory_trace.get("pressure_level", 0.15),
        "knowledge_score": memory_trace.get("knowledge_score", 0.1),
        "action_pattern": action_pattern,

        "tension_trend": tension_trend,
        "investigation_status": investigation_status,
        "conflict_relations": relation_analysis["conflict_relation_count"],
        "cooperative_relations": relation_analysis["cooperative_relation_count"],
        "relation_type_distribution": relation_analysis["relation_type_distribution"],

        "key_signals_from_events": event_analysis["key_signals"],
        "most_mentioned_entities": event_analysis["most_mentioned_entities"],
        "event_type_distribution": event_analysis["event_type_distribution"],

        "evidence_synopsis": evidence_synopsis,
        "known_entity_summaries": known_entity_summaries,
    }
    return {"observation_summary": summary}