from __future__ import annotations

from collections import Counter

from app.simulation.schemas import AgentContext
from app.simulation.schemas import Observation
from app.simulation.schemas import WorldStateSnapshot

MAX_VISIBLE_EVENTS = 5
MAX_KNOWN_ENTITIES = 5
MAX_KNOWN_RELATIONS = 6
MAX_GRAPH_NEIGHBORS = 5
MAX_RECENT_EVENT_TITLE_LENGTH = 80
MAX_RECENT_EVENT_DESC_LENGTH = 140
MAX_VISIBLE_EVENTS_CAP = 25
MAX_KNOWN_ENTITIES_CAP = 15
MAX_KNOWN_RELATIONS_CAP = 20
MAX_GRAPH_NEIGHBORS_CAP = 15
VISION_GROWTH_RATE = 4


def _filter_evidence_for_agent(
    evidence_map: dict,
    entity_id: str,
    known_entity_ids: set[str],
    role_type: str,
) -> dict:
    if not evidence_map:
        return {}
    relevant = {}
    relevant_ids = known_entity_ids | {entity_id}
    for eid, profile in evidence_map.items():
        if not isinstance(profile, dict):
            continue
        if eid in relevant_ids:
            trimmed_profile = {
                "entity_id": eid,
                "entity_name": profile.get("entity_name", eid[:12]),
                "suspicion_score": profile.get("suspicion_score", 0.0),
                "accusation_count": profile.get("accusation_count", 0),
                "investigative_hits": profile.get("investigative_hits", 0),
                "defense_count": profile.get("defense_count", 0),
            }
            claims = profile.get("claims", [])
            if claims:
                trimmed_profile["recent_claims"] = claims[-3:]
            defenses = profile.get("defenses", [])
            if defenses:
                trimmed_profile["recent_defenses"] = defenses[-2:]
            physical = profile.get("physical_evidence_list", [])
            if physical:
                trimmed_profile["physical_evidence_count"] = len(physical)
            relevant[eid] = trimmed_profile
    if role_type in {"suspect", "witness"} and entity_id in evidence_map:
        own = evidence_map[entity_id]
        if isinstance(own, dict):
            relevant.setdefault(entity_id, {}).update({
                "own_suspicion_score": own.get("suspicion_score", 0.0),
                "own_accusation_count": own.get("accusation_count", 0),
                "own_investigative_hits": own.get("investigative_hits", 0),
                "own_defense_count": own.get("defense_count", 0),
            })
    return relevant


def _dynamic_limits(round_no: int) -> tuple[int, int, int, int]:
    max_events = min(MAX_VISIBLE_EVENTS + round_no // VISION_GROWTH_RATE, MAX_VISIBLE_EVENTS_CAP)
    max_entities = min(MAX_KNOWN_ENTITIES + round_no // VISION_GROWTH_RATE, MAX_KNOWN_ENTITIES_CAP)
    max_relations = min(MAX_KNOWN_RELATIONS + round_no // VISION_GROWTH_RATE, MAX_KNOWN_RELATIONS_CAP)
    max_neighbors = min(MAX_GRAPH_NEIGHBORS + round_no // VISION_GROWTH_RATE, MAX_GRAPH_NEIGHBORS_CAP)
    return max_events, max_entities, max_relations, max_neighbors


def build_agent_context(
    *,
    agent,
    world_state: WorldStateSnapshot,
    recent_events: list[dict],
    intervention_context: dict | None = None,
    compact: bool = False,
) -> AgentContext:
    graph_snapshot = world_state.graph_snapshot or {"nodes": [], "edges": []}

    if compact:
        # Compact mode: only identity and goals, no graph snapshot.
        # Used by the LLM tool-loop path where the agent queries data on-demand.
        private_truth = _normalize_private_truth((agent.persona_json or {}).get("private_truth"))
        observation = Observation(
            round_no=world_state.round_no,
            visible_event_ids=[],
            visible_events=[],
            known_entities=[],
            known_relations=[],
            graph_neighbors=[],
            local_metrics=_trim_metrics(world_state.metrics),
            intervention_hints=[intervention_context] if intervention_context else [],
            evidence_map=_filter_evidence_for_agent(
                evidence_map=dict(world_state.evidence_map or {}),
                entity_id=str(agent.entity_id),
                known_entity_ids=set(),
                role_type=agent.role_type,
            ),
        )
        return AgentContext(
            agent_id=str(agent.id),
            entity_id=str(agent.entity_id),
            role_type=agent.role_type,
            goals=list(agent.goals_json or []),
            beliefs=list(agent.beliefs_json or []),
            traits=list(agent.traits_json or []),
            knowledge_scope=list(agent.knowledge_scope_json or []),
            relations=list(agent.relations_json or []),
            action_space=list(agent.action_space_json or []),
            persona={**dict(agent.persona_json or {}), "private_truth": private_truth},
            memory_trace={},
            observation=observation,
        )

    previous_agent_state = next(
        (item for item in world_state.agent_states if item.get("agent_id") == str(agent.id)),
        {},
    )

    round_no = world_state.round_no
    _max_events, _max_entities, _max_relations, _max_neighbors = _dynamic_limits(round_no)

    # Combined graph pass: build known_entities, known_relations, graph_neighbors
    entity_id = str(agent.entity_id)
    known_entities, known_relations, graph_neighbors = _build_agent_graph_view(
        graph_snapshot, entity_id,
        max_entities=_max_entities,
        max_relations=_max_relations,
        max_neighbors=_max_neighbors,
    )
    known_entities = known_entities[:_max_entities]
    known_relations = known_relations[:_max_relations]
    graph_neighbors = graph_neighbors[:_max_neighbors]
    trimmed_events = _trim_recent_events(recent_events, max_events=_max_events)
    private_truth = _normalize_private_truth((agent.persona_json or {}).get("private_truth"))

    relevant_evidence = _filter_evidence_for_agent(
        evidence_map=dict(world_state.evidence_map or {}),
        entity_id=entity_id,
        known_entity_ids={e.get("id", "") for e in known_entities if isinstance(e, dict)},
        role_type=agent.role_type,
    )

    memory_trace = {
        "last_actions": list(previous_agent_state.get("last_actions", [])),
        "selected_action": previous_agent_state.get("selected_action"),
        "pressure_level": previous_agent_state.get("pressure_level", 0.15),
        "knowledge_score": previous_agent_state.get("knowledge_score", 0.1),
        "recent_event_titles": [event["title"][:MAX_RECENT_EVENT_TITLE_LENGTH] for event in trimmed_events[-3:]],
        "recent_event_descriptions": [event["description"][:MAX_RECENT_EVENT_DESC_LENGTH] for event in trimmed_events[-2:]],
        "graph_neighbor_count": len(graph_neighbors),
        "known_relation_count": len(known_relations),
        "private_truth_active": bool(private_truth.get("is_perpetrator") or private_truth.get("text")),
        "decision_history": list(previous_agent_state.get("decision_history", []))[-5:],
        "dialogue_history": list(previous_agent_state.get("dialogue_history", []))[-6:],
    }
    observation = Observation(
        round_no=world_state.round_no,
        visible_event_ids=[event["event_code"] for event in trimmed_events],
        visible_events=trimmed_events,
        known_entities=known_entities,
        known_relations=known_relations,
        graph_neighbors=graph_neighbors,
        local_metrics=_trim_metrics(world_state.metrics),
        intervention_hints=[intervention_context] if intervention_context else [],
        evidence_map=relevant_evidence,
    )
    return AgentContext(
        agent_id=str(agent.id),
        entity_id=entity_id,
        role_type=agent.role_type,
        goals=list(agent.goals_json or []),
        beliefs=list(agent.beliefs_json or []),
        traits=list(agent.traits_json or []),
        knowledge_scope=list(agent.knowledge_scope_json or []),
        relations=list(agent.relations_json or []),
        action_space=_filter_action_space(
            list(agent.action_space_json or []),
            role_type=agent.role_type,
            pressure_level=previous_agent_state.get("pressure_level", 0.15),
            knowledge_score=previous_agent_state.get("knowledge_score", 0.1),
            last_actions=list(previous_agent_state.get("last_actions", [])),
            round_no=world_state.round_no,
        ),
        persona={**dict(agent.persona_json or {}), "private_truth": private_truth},
        memory_trace=memory_trace,
        observation=observation,
    )


def _build_agent_graph_view(
    graph_snapshot: dict, entity_id: str, *,
    max_entities: int = MAX_KNOWN_ENTITIES,
    max_relations: int = MAX_KNOWN_RELATIONS,
    max_neighbors: int = MAX_GRAPH_NEIGHBORS,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Single-pass graph traversal: produces known_entities, known_relations, graph_neighbors.

    Previously 3 separate functions (5 full-graph passes). Now 1 function (1 pass).
    """
    nodes = graph_snapshot.get("nodes", [])
    edges = graph_snapshot.get("edges", [])

    # Build node_map once
    node_map: dict[str, dict] = {}
    for node in nodes:
        nid = node.get("id")
        if nid:
            node_map[nid] = node

    # Build known_entities, known_relations, graph_neighbors from graph
    related_ids: set[str] = {entity_id}
    relations_out: list[dict] = []
    neighbors_out: list[dict] = []

    for edge in edges:
        src = edge.get("source")
        tgt = edge.get("target")
        if not src or not tgt:
            continue

        trimmed = _trim_edge(edge)

        # For known_relations: edges involving this entity
        if src == entity_id or tgt == entity_id:
            relations_out.append(trimmed)
            other = tgt if src == entity_id else src
            related_ids.add(other)

        # For graph_neighbors: neighbor nodes reachable via edges
        if src == entity_id and tgt in node_map:
            neighbors_out.append({"edge": trimmed, "node": _trim_node(node_map[tgt])})
        elif tgt == entity_id and src in node_map:
            neighbors_out.append({"edge": trimmed, "node": _trim_node(node_map[src])})

    # Build known_entities from related_ids (trim + deduplicate)
    known_entities = [
        _trim_node(node_map[eid])
        for eid in related_ids
        if eid in node_map
    ][:max_entities]

    known_relations = relations_out[:max_relations]
    graph_neighbors = neighbors_out[:max_neighbors]

    return known_entities, known_relations, graph_neighbors


def _filter_action_space(
    base_actions: list[str],
    *,
    role_type: str,
    pressure_level: float,
    knowledge_score: float,
    last_actions: list[dict],
    round_no: int,
) -> list[str]:
    """Dynamically filter action space based on agent state."""
    if not base_actions:
        return base_actions

    filtered = list(base_actions)
    recent_types = [
        a if isinstance(a, str) else a.get("action_type", "")
        for a in last_actions[-3:]
    ]
    recent_type_counts = Counter(recent_types)

    # Remove actions the agent has repeated for 3+ consecutive rounds
    for action_type, count in recent_type_counts.items():
        if count >= 3 and action_type in filtered:
            filtered = [a for a in filtered if a != action_type]

    # High-pressure pruning
    if pressure_level > 0.7:
        high_risk_actions = {"hide", "deny", "confront", "accuse"} if role_type == "suspect" else {"surveil", "cross_examine"}
        filtered = [a for a in filtered if a not in high_risk_actions]

    # Low-pressure expands options (suspects can act more freely)
    if pressure_level < 0.3 and role_type == "suspect" and "deflect" not in filtered and "deflect" in base_actions:
        filtered.append("deflect")

    # High-knowledge removes basic actions
    if knowledge_score > 0.7 and {"collect", "verify"}.intersection(filtered):
        for basic in {"collect", "verify"}:
            if basic in filtered and len(filtered) > 2:
                filtered.remove(basic)

    # Ensure at least 1 action remains
    if not filtered:
        filtered = base_actions[:1]

    return filtered


def _trim_recent_events(recent_events: list[dict], max_events: int = MAX_VISIBLE_EVENTS) -> list[dict]:
    trimmed = []
    for event in recent_events[-max_events:]:
        entry = {
            "event_code": event.get("event_code"),
            "title": (event.get("title") or "")[:MAX_RECENT_EVENT_TITLE_LENGTH],
            "description": (event.get("description") or "")[:MAX_RECENT_EVENT_DESC_LENGTH],
            "round_no": event.get("round_no"),
        }
        # Preserve expensive-to-build extra fields (interaction transcripts, etc.)
        for extra_key in ("interaction_transcripts", "statement_history"):
            if extra_key in event:
                entry[extra_key] = event[extra_key]
        trimmed.append(entry)
    return trimmed


def _trim_metrics(metrics: dict) -> dict:
    priority_keys = [
        "tension_level",
        "investigation_progress",
        "suspicion_score",
        "witness_cooperation",
        "attention_level",
        "public_sentiment",
        "exploration_mode",
        "stagnation_rounds",
        "active_agents",
        "scenario_type",
    ]
    return {key: metrics.get(key) for key in priority_keys if key in metrics}


def _trim_node(node: dict) -> dict:
    attrs = dict(node.get("attrs") or {})
    trimmed_attrs = {
        key: attrs.get(key)
        for key in ["entity_code", "summary", "source_type", "dynamic_state", "agent_state"]
        if key in attrs
    }
    if isinstance(trimmed_attrs.get("summary"), str):
        trimmed_attrs["summary"] = trimmed_attrs["summary"][:120]
    return {
        "id": node.get("id"),
        "label": node.get("label"),
        "type": node.get("type"),
        "attrs": trimmed_attrs,
    }


def _trim_edge(edge: dict) -> dict:
    attrs = dict(edge.get("attrs") or {})
    trimmed_attrs = {
        key: attrs.get(key)
        for key in ["source_type", "judge_status", "based_on_action", "decision_source", "action_type"]
        if key in attrs
    }
    return {
        "id": edge.get("id"),
        "source": edge.get("source"),
        "target": edge.get("target"),
        "type": edge.get("type"),
        "weight": edge.get("weight"),
        "attrs": trimmed_attrs,
    }


def _normalize_private_truth(value) -> dict:
    if isinstance(value, dict):
        return {
            **value,
            "text": str(value.get("text") or value.get("summary") or ""),
            "is_perpetrator": bool(value.get("is_perpetrator", False)),
        }
    if isinstance(value, str):
        return {"text": value, "is_perpetrator": True}
    return {"text": "", "is_perpetrator": False}
