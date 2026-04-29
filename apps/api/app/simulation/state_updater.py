from __future__ import annotations

import logging

from app.simulation.schemas import WorldStateSnapshot
from app.services.graph_dedup import graph_edge_fingerprint
from app.services.graph_dedup import graph_node_fingerprint

logger = logging.getLogger(__name__)


def _edge_semantic_key(source: str | None, target: str | None, edge_type: str | None) -> tuple[str, str, str]:
    return (str(source or ""), str(target or ""), str(edge_type or ""))


def _append_history(history: list, entry: dict, *, max_entries: int = 5) -> list:
    history.append(entry)
    return history[-max_entries:]


def _append_dialogue_history(
    history: list,
    *,
    decision_results: list | None = None,
    agent_id: str = "",
    round_no: int = 0,
    max_entries: int = 6,
) -> list:
    if decision_results:
        for result in decision_results:
            if getattr(result, "agent_id", None) == agent_id:
                utterance = getattr(result, "utterance", None) or ""
                info_share = list(getattr(result, "information_share", []) or [])
                if utterance or info_share:
                    history.append({
                        "round": round_no,
                        "utterance": (utterance or "")[:200],
                        "information_share": info_share[:3],
                        "selected_action": getattr(result, "selected_action_type", None),
                    })
                    break
    return history[-max_entries:]


class StateUpdater:
    def update(
        self,
        *,
        current_state: WorldStateSnapshot,
        accepted_actions: list,
        events: list[dict],
        agents: list,
        scenario_type: str,
        decision_results: list | None = None,
        interaction_sessions: list | None = None,
        graph_updates=None,
    ) -> WorldStateSnapshot:
        metrics = dict(current_state.metrics)
        metrics["scenario_type"] = scenario_type
        metrics["active_agents"] = len(agents)
        metrics["action_count"] = len(accepted_actions)
        metrics["event_count"] = len(events)
        agent_action_map = {str(agent.id): [] for agent in agents}
        for action in accepted_actions:
            agent_action_map[action.actor_agent_id].append(action)

        tension_delta = 0.0
        disclosure_delta = 0.0
        investigative_action_count = 0
        for action in accepted_actions:
            at = action.action_type
            if at in {"collect", "verify", "question"}:
                investigative_action_count += 1
            if scenario_type == "case_reasoning":
                if at in {"collect", "verify", "question"}:
                    metrics["investigation_progress"] = metrics.get("investigation_progress", 0) + 1
                    tension_delta += 0.06
                if at in {"hide", "deny", "withhold"}:
                    metrics["suspicion_score"] = round(min(1.0, metrics.get("suspicion_score", 0.0) + 0.07), 2)
                    tension_delta += 0.04
                if at in {"speak", "clarify", "respond"}:
                    disclosure_delta += 0.12
            elif scenario_type == "social_opinion":
                if at in {"announce", "clarify", "comment", "question", "broadcast", "repost"}:
                    disclosure_delta += 0.1
                if at in {"amplify", "spread"}:
                    metrics["attention_level"] = metrics.get("attention_level", 0) + 2
                    metrics["public_sentiment"] = round(
                        min(1.0, metrics.get("public_sentiment", 0.0) + 0.08),
                        2,
                    )
            elif scenario_type == "world_cup_sim":
                if at in {
                    "adjust",
                    "press_conference",
                    "substitute",
                    "hype",
                    "interview",
                    "headline",
                    "chant",
                    "react",
                    "travel_story",
                }:
                    metrics["broadcast_heat"] = int(metrics.get("broadcast_heat", 0)) + 1
                    metrics["match_tension"] = round(
                        min(1.0, float(metrics.get("match_tension", 0.2)) + 0.04),
                        2,
                    )
                    tension_delta += 0.05
            elif scenario_type == "peer_review":
                if at in {
                    "revise",
                    "rebut",
                    "acknowledge",
                    "score",
                    "question_merit",
                    "suggest_cite",
                    "synthesize",
                    "ruling",
                    "escalate",
                }:
                    metrics["review_depth"] = int(metrics.get("review_depth", 0)) + 1
                    metrics["friction_index"] = round(
                        min(1.0, float(metrics.get("friction_index", 0.15)) + 0.05),
                        2,
                    )
                    tension_delta += 0.04
            elif scenario_type == "three_kingdoms":
                if at in {
                    "march",
                    "parley",
                    "fortify",
                    "stratagem",
                    "briefing",
                    "dissuade",
                    "alliance",
                    "truce",
                    "intelligence",
                }:
                    metrics["plot_momentum"] = int(metrics.get("plot_momentum", 0)) + 1
                    metrics["realm_tension"] = round(
                        min(1.0, float(metrics.get("realm_tension", 0.2)) + 0.04),
                        2,
                    )
                    tension_delta += 0.06

        if scenario_type == "social_opinion":
            metrics["public_sentiment"] = round(min(1.0, metrics.get("public_sentiment", 0.0) + disclosure_delta), 2)
            metrics["attention_level"] = metrics.get("attention_level", 0) + len(events)
        elif scenario_type == "case_reasoning":
            # investigation_progress 已在上方按动作类型累计，避免重复叠加导致"虚假加速"。
            metrics["witness_cooperation"] = round(min(1.0, metrics.get("witness_cooperation", 0.15) + disclosure_delta), 2)

        metrics["tension_level"] = round(min(1.0, metrics.get("tension_level", 0.1) + tension_delta), 2)

        previous_agent_state_map = {
            item["agent_id"]: item
            for item in current_state.agent_states
            if item.get("agent_id")
        }
        agent_states = []
        agent_states_by_entity_id: dict[str, dict] = {}
        for agent in agents:
            agent_id = str(agent.id)
            prior_state = previous_agent_state_map.get(agent_id, {})
            actions = agent_action_map.get(agent_id, [])
            last_action_types = [item.action_type for item in actions]
            pressure = round(min(1.0, float(prior_state.get("pressure_level", 0.15)) + 0.08 * len(actions)), 2)
            knowledge = round(
                min(1.0, float(prior_state.get("knowledge_score", 0.1)) + 0.05 * len([a for a in actions if a.action_type in {"collect", "verify", "speak"}])),
                2,
            )
            state = {
                "agent_id": agent_id,
                "entity_id": str(agent.entity_id),
                "role_type": agent.role_type,
                "last_round_action_count": len(actions),
                "last_actions": last_action_types,
                "pressure_level": pressure,
                "knowledge_score": knowledge,
                "selected_action": last_action_types[0] if last_action_types else None,
                "decision_history": _append_history(
                    list(prior_state.get("decision_history", [])),
                    {"round": current_state.round_no + 1, "action": last_action_types[0] if last_action_types else None, "reason": actions[0].reason[:120] if actions and actions[0].reason else ""},
                    max_entries=5,
                ),
                "dialogue_history": _append_dialogue_history(
                    list(prior_state.get("dialogue_history", [])),
                    decision_results=decision_results,
                    agent_id=agent_id,
                    round_no=current_state.round_no + 1,
                    max_entries=6,
                ),
            }
            agent_states.append(state)
            agent_states_by_entity_id[state["entity_id"]] = state

        # Pre-compute shared data to avoid O(A×M) patterns

        entity_states = []
        for agent in agents:
            matching_actions = agent_action_map.get(str(agent.id), [])
            exposure = 0.0
            if agent.role_type == "suspect":
                exposure = min(1.0, 0.2 + 0.12 * investigative_action_count)
            elif agent.role_type == "witness":
                witness_speak_count = len([a for a in matching_actions if a.action_type == "speak"])
                exposure = min(1.0, 0.15 + 0.15 * witness_speak_count)
            entity_states.append(
                {
                    "entity_id": str(agent.entity_id),
                    "role_type": agent.role_type,
                    "exposure_score": round(exposure, 2),
                    "last_round_visible": bool(matching_actions),
                }
            )

        relationship_deltas = [
            {
                "from_agent_id": action.actor_agent_id,
                "from_entity_id": action.actor_entity_id,
                "to_entity_id": action.target_entity_id,
                "action_type": action.action_type,
                "impact": "trust_up" if action.action_type in {"speak", "clarify", "respond"} else "pressure_up",
            }
            for action in accepted_actions
            if action.target_entity_id
        ]

        # ── Evidence tracking per entity (generic: works for any scenario type) ──
        evidence_map = dict(current_state.evidence_map or {})
        # Build entity_id -> entity_name lookup from graph
        entity_name_map: dict[str, str] = {}
        for n in (current_state.graph_snapshot or {}).get("nodes", []):
            nid = n.get("id", "")
            if nid:
                entity_name_map[nid] = n.get("label", nid[:12])

        # Pre-scan graph for evidence-type nodes linked to person entities
        evidence_links: dict[str, list[dict]] = {}
        nodes_by_id = {n.get("id", ""): n for n in (current_state.graph_snapshot or {}).get("nodes", [])}
        for edge in (current_state.graph_snapshot or {}).get("edges", []):
            source = edge.get("source", "")
            target = edge.get("target", "")
            source_node = nodes_by_id.get(source, {})
            target_node = nodes_by_id.get(target, {})
            source_type = source_node.get("type", "")
            target_type = target_node.get("type", "")
            source_label = entity_name_map.get(source, source_node.get("label", ""))
            target_label = entity_name_map.get(target, target_node.get("label", ""))
            if source_type in ("physical_evidence", "evidence", "item") and target_type == "person":
                evidence_links.setdefault(target, []).append({"label": source_label, "edge_type": edge.get("type", "?"), "id": source})
            if source_type == "person" and target_type in ("physical_evidence", "evidence", "item"):
                evidence_links.setdefault(source, []).append({"label": target_label, "edge_type": edge.get("type", "?"), "id": target})

        # Universal semantic sets (works across all scenario types + LLM-generated Chinese actions)
        probing_actions_en = {"question", "collect", "verify", "cross_examine", "surveil", "investigate", "query", "cross_check"}
        defensive_actions_en = {"deny", "hide", "withhold", "deflect", "mislead"}
        targeting_actions_en = {"accuse", "suspect", "confront", "counter_claim"}

        def classify_action(at: str) -> str:
            """Classify action type into 'probe' / 'target' / 'defend' / 'neutral'."""
            if at in probing_actions_en:
                return "probe"
            if at in defensive_actions_en:
                return "defend"
            if at in targeting_actions_en:
                return "target"
            if any(kw in at for kw in ("指出", "将嫌疑引向", "指控", "怀疑", "质疑", "嫌疑")):
                return "target"
            if any(kw in at for kw in ("否认", "辩解", "坚持")):
                return "defend"
            if any(kw in at for kw in ("调查", "核实", "询问", "收集")):
                return "probe"
            return "neutral"

        # Build reverse map: person name -> entity_id (for Chinese name matching in action_type)
        name_to_eid: dict[str, str] = {}
        for n in (current_state.graph_snapshot or {}).get("nodes", []):
            if n.get("type") == "person" and n.get("id") and n.get("label"):
                name_to_eid[n["label"]] = n["id"]

        for action in accepted_actions:
            at = action.action_type
            category = classify_action(at)

            # Determine which entity is the subject of this action
            # Priority: 1) name mention in action_type text, 2) target_entity_id, 3) actor's own entity
            subject_eid: str | None = None
            # Scan action_type (Chinese text like "指出陈德福的反常行为") for person names
            for pname, pid in name_to_eid.items():
                if pname and pname in at:
                    subject_eid = pid
                    break
            # Fallback: target_entity_id
            if subject_eid is None and action.target_entity_id:
                subject_eid = action.target_entity_id

            if category in ("target", "probe") and subject_eid:
                profile = evidence_map.setdefault(subject_eid, {
                    "entity_id": subject_eid,
                    "entity_name": entity_name_map.get(subject_eid, subject_eid[:12]),
                    "suspicion_score": 0.0, "accusation_count": 0,
                    "investigative_hits": 0, "defense_count": 0,
                    "motive_strength": 0.0, "claims": [], "defenses": [],
                    "physical_evidence_list": [],
                })
                # Track claim
                if action.reason:
                    claims_list = profile.setdefault("claims", [])
                    claim_text = action.reason.strip()[:200]
                    if not any(c["text"] == claim_text for c in claims_list):
                        tag = "[调查]" if category == "probe" else "[指控]"
                        claims_list.append({
                            "round": current_state.round_no + 1,
                            "source": entity_name_map.get(action.actor_entity_id, "") or action.actor_agent_id[:8],
                            "text": f"{tag} {claim_text}",
                        })
                        profile["claims"] = claims_list[-10:]
                # Score adjustment
                delta = 0.15 if category == "target" else 0.10
                profile["suspicion_score"] = round(min(1.0, profile["suspicion_score"] + delta), 2)
                if category == "target":
                    profile["accusation_count"] += 1
                else:
                    profile["investigative_hits"] += 1

            # Defensive: lower suspicion on actor's own entity, store defense
            if category == "defend":
                actor_eid = action.actor_entity_id
                if actor_eid:
                    actor_profile = evidence_map.setdefault(actor_eid, {
                        "entity_id": actor_eid,
                        "entity_name": entity_name_map.get(actor_eid, actor_eid[:12]),
                        "suspicion_score": 0.0, "accusation_count": 0,
                        "investigative_hits": 0, "defense_count": 0,
                        "motive_strength": 0.0, "claims": [], "defenses": [],
                        "physical_evidence_list": [],
                    })
                    actor_profile["suspicion_score"] = round(max(0.0, actor_profile["suspicion_score"] - 0.03), 2)
                    actor_profile["defense_count"] += 1
                    if action.reason:
                        defenses_list = actor_profile.setdefault("defenses", [])
                        defense_text = action.reason.strip()[:200]
                        if not any(d["text"] == defense_text for d in defenses_list):
                            defenses_list.append({
                                "round": current_state.round_no + 1,
                                "text": defense_text,
                            })
                            actor_profile["defenses"] = defenses_list[-10:]

        # Attach physical evidence links to each person entity's profile
        for eid, links in evidence_links.items():
            profile = evidence_map.setdefault(eid, {
                "entity_id": eid,
                "entity_name": entity_name_map.get(eid, eid[:12]),
                "suspicion_score": 0.0,
                "accusation_count": 0,
                "investigative_hits": 0,
                "defense_count": 0,
                "motive_strength": 0.0,
                "claims": [],
                "defenses": [],
                "physical_evidence_list": [],
            })
            existing_labels = {e.get("label", "") for e in profile.get("physical_evidence_list", [])}
            for link in links:
                if link["label"] and link["label"] not in existing_labels:
                    existing_labels.add(link["label"])
                    profile.setdefault("physical_evidence_list", []).append(link)
                    profile["physical_evidence_list"] = profile["physical_evidence_list"][-5:]

        # Transfer motive_strength from graph relationships (conflicts_with)
        for edge in (current_state.graph_snapshot or {}).get("edges", []):
            if edge.get("type") in ("conflicts_with", "opposes"):
                target_id = edge.get("target", "")
                if target_id in evidence_map:
                    evidence_map[target_id]["motive_strength"] = round(
                        min(1.0, evidence_map[target_id]["motive_strength"] + abs(edge.get("weight", 0) or 0)), 2
                    )

        graph_snapshot = self._update_graph_snapshot(
            current_state=current_state,
            accepted_actions=accepted_actions,
            events=events,
            entity_states=entity_states,
            agent_states=agent_states,
            agent_states_by_entity_id=agent_states_by_entity_id,
            relationship_deltas=relationship_deltas,
            graph_updates=graph_updates,
        )

        active_variables = list(current_state.active_variables)
        active_variables.extend(
            [
                {"name": "tension_level", "value": metrics["tension_level"]},
                {"name": "action_count", "value": metrics["action_count"]},
            ]
        )

        return WorldStateSnapshot(
            round_no=current_state.round_no + 1,
            agent_states=agent_states,
            entity_states=entity_states,
            relationship_deltas=relationship_deltas,
            graph_snapshot=graph_snapshot,
            interaction_sessions=[item.to_dict() for item in (interaction_sessions or [])],
            agent_cognition_logs=self._build_agent_cognition_logs(decision_results or []),
            active_variables=active_variables[-8:],
            recent_event_ids=[],
            metrics=metrics,
            branch_source=current_state.branch_source,
            evidence_map=evidence_map,
        )

    def _build_agent_cognition_logs(self, decision_results: list) -> list[dict]:
        logs = []
        for result in decision_results:
            logs.append(
                {
                    "agent_id": result.agent_id,
                    "observation_summary": dict(result.observation_summary or {}),
                    "belief_updates": dict(result.belief_updates or {}),
                    "candidate_actions": [action.to_dict() for action in result.candidate_actions],
                    "final_decision": {
                        "summary": result.decision_summary,
                        "confidence": result.decision_confidence,
                        "selected_action_type": result.selected_action_type,
                        "rationale": result.decision_rationale,
                        "priority_score": result.priority_score,
                        "risk_score": result.risk_score,
                        "utterance": result.utterance,
                        "information_share": list(result.information_share or []),
                        "plan_source_method": result.plan_source_method,
                        "reflection_source_method": result.reflection_source_method,
                    },
                    "dialogue_transcript": list(result.dialogue_transcript or []),
                    "reflection_notes": list(result.reflection_notes or []),
                    "llm_raw_plan": dict(result.llm_raw_plan or {}),
                    "llm_raw_reflection": dict(result.llm_raw_reflection or {}),
                    "session_key": f"agent-{result.agent_id}",
                }
            )
        return logs

    def _update_graph_snapshot(
        self,
        *,
        current_state: WorldStateSnapshot,
        accepted_actions: list,
        events: list[dict],
        entity_states: list[dict],
        agent_states: list[dict],
        agent_states_by_entity_id: dict[str, dict],  # pre-built to avoid O(A²)
        relationship_deltas: list[dict],
        graph_updates,
    ) -> dict:
        source = current_state.graph_snapshot or {"nodes": [], "edges": [], "metadata": {}}
        nodes = list(source.get("nodes") or [])
        raw_edges = list(source.get("edges") or [])
        edges: list[dict] = []
        seen_edge_ids: set[str] = set()
        seen_semantic_keys: set[tuple[str, str, str]] = set()
        for edge in raw_edges:
            edge_id = str(edge.get("id") or "")
            semantic_key = _edge_semantic_key(edge.get("source"), edge.get("target"), edge.get("type"))
            if edge_id and edge_id in seen_edge_ids:
                continue
            if semantic_key in seen_semantic_keys:
                continue
            if edge_id:
                seen_edge_ids.add(edge_id)
            seen_semantic_keys.add(semantic_key)
            edges.append(edge)
        metadata = dict(source.get("metadata") or {})
        graph_snapshot = {"nodes": nodes, "edges": edges, "metadata": metadata}

        # Decay existing edge weights by 5% per round to prevent unbounded growth.
        # Edges that keep getting reinforced will still grow, but stale edges fade.
        EDGE_WEIGHT_DECAY = 0.95
        EDGE_WEIGHT_MAX = 3.0
        for edge in edges:
            weight = float(edge.get("weight") or 0)
            if weight > 0:
                edge["weight"] = round(min(weight * EDGE_WEIGHT_DECAY, EDGE_WEIGHT_MAX), 3)

        # Reuse _fp cached by graph_judge_engine
        node_map: dict[str, dict] = {}
        node_fp_map: dict[str, dict] = {}
        for item in nodes:
            item_id = item.get("id")
            if not item_id:
                continue
            node_map[item_id] = item
            node_fp = item.get("_fp") or graph_node_fingerprint(
                node_type=item.get("type"),
                label=item.get("label"),
                attrs=item.get("attrs"),
            )
            if node_fp:
                node_fp_map[node_fp] = item

        # Attach dynamic_state and agent_state to nodes (O(A²) → O(A) via dict lookup)
        for entity_state in entity_states:
            node = node_map.get(entity_state["entity_id"])
            if node is None:
                continue
            attrs = dict(node.get("attrs") or {})
            attrs["dynamic_state"] = entity_state
            matching_agent_state = agent_states_by_entity_id.get(entity_state["entity_id"])
            if matching_agent_state:
                attrs["agent_state"] = matching_agent_state
            node["attrs"] = attrs

        # Reuse _fp cached by graph_judge_engine
        edge_map: dict[str, dict] = {}
        edge_fp_map: dict[str, dict] = {}
        edge_semantic_map: dict[tuple[str, str, str], dict] = {}
        for item in edges:
            item_id = item.get("id")
            if not item_id:
                continue
            edge_map[item_id] = item
            edge_semantic_map[_edge_semantic_key(item.get("source"), item.get("target"), item.get("type"))] = item
            edge_fp = item.get("_fp") or graph_edge_fingerprint(
                source=item.get("source"),
                target=item.get("target"),
                edge_type=item.get("type"),
            )
            if edge_fp:
                edge_fp_map[edge_fp] = item

        for delta_index, delta in enumerate(relationship_deltas, start=1):
            delta_from_id = delta.get("from_entity_id")
            delta_to_id = delta.get("to_entity_id")
            if not delta_from_id or not delta_to_id:
                continue
            impact = delta.get("impact") or "dynamic"
            edge_id = f"dynamic:{delta_from_id}:{delta_to_id}:{impact}"
            semantic_key = _edge_semantic_key(delta_from_id, delta_to_id, impact)
            existing = edge_map.get(edge_id) or edge_semantic_map.get(semantic_key)
            if existing:
                existing["weight"] = round(float(existing.get("weight") or 0) + 0.1, 2)
                existing["attrs"] = {
                    **(existing.get("attrs") or {}),
                    "last_action_type": delta.get("action_type"),
                    "last_impact": impact,
                }
                continue
            new_edge = {
                "id": edge_id,
                "source": delta_from_id,
                "target": delta_to_id,
                "type": impact,
                "weight": 0.1,
                "attrs": {
                    "source_type": "simulation_delta",
                    "last_action_type": delta.get("action_type"),
                    "last_impact": impact,
                },
            }
            edges.append(new_edge)
            edge_map[edge_id] = new_edge
            edge_semantic_map[semantic_key] = new_edge

        if graph_updates is not None:
            for node in getattr(graph_updates, "new_nodes", []):
                node_fp = graph_node_fingerprint(node_type=node.node_type, label=node.label, attrs=node.attrs)
                existing_node = node_map.get(node.node_id) or node_fp_map.get(node_fp)
                if existing_node is not None:
                    continue
                graph_node = {
                    "id": node.node_id,
                    "label": node.label,
                    "type": node.node_type,
                    "attrs": dict(node.attrs or {}),
                }
                nodes.append(graph_node)
                node_map[node.node_id] = graph_node
                if node_fp:
                    node_fp_map[node_fp] = graph_node
            for edge in list(getattr(graph_updates, "new_edges", [])) + list(getattr(graph_updates, "updated_edges", [])):
                # Validate that both source and target nodes exist in the graph
                # to prevent phantom edge references from polluting the snapshot.
                edge_source = edge.source
                edge_target = edge.target
                if edge_source not in node_map or edge_target not in node_map:
                    logger.warning(
                        "Skipping graph edge %s (%s→%s): source or target node not in snapshot",
                        edge.edge_id, edge_source, edge_target,
                    )
                    continue
                edge_fp = graph_edge_fingerprint(
                    source=edge_source,
                    target=edge_target,
                    edge_type=edge.edge_type,
                )
                semantic_key = _edge_semantic_key(edge_source, edge_target, edge.edge_type)
                existing_edge = edge_map.get(edge.edge_id) or edge_fp_map.get(edge_fp) or edge_semantic_map.get(semantic_key)
                graph_edge = {
                    "id": (existing_edge or {}).get("id") or edge.edge_id,
                    "source": edge_source,
                    "target": edge_target,
                    "type": edge.edge_type,
                    "weight": edge.weight,
                    "attrs": dict(edge.attrs or {}),
                }
                if existing_edge is not None:
                    existing_edge.update(graph_edge)
                    continue
                edges.append(graph_edge)
                edge_map[graph_edge["id"]] = graph_edge
                edge_semantic_map[semantic_key] = graph_edge
                if edge_fp:
                    edge_fp_map[edge_fp] = graph_edge

        metadata["last_round_summary"] = {
            "accepted_action_count": len(accepted_actions),
            "event_count": len(events),
            "created_graph_nodes": len(getattr(graph_updates, "new_nodes", [])) if graph_updates is not None else 0,
            "created_graph_edges": len(getattr(graph_updates, "new_edges", [])) if graph_updates is not None else 0,
            "updated_graph_edges": len(getattr(graph_updates, "updated_edges", [])) if graph_updates is not None else 0,
            "graph_judge_source_method": getattr(graph_updates, "source_method", "rule_graph_judge")
            if graph_updates is not None
            else "rule_graph_judge",
        }
        metadata["graph_explanation"] = {
            "summary": (
                f"当前图谱包含{len(nodes)}个节点和{len(edges)}条边；"
                f"最近一轮新增{metadata['last_round_summary']['created_graph_nodes']}个节点、"
                f"{metadata['last_round_summary']['created_graph_edges']}条边。"
            ),
            "recent_notes": list(getattr(graph_updates, "notes", [])) if graph_updates is not None else [],
        }

        for event_index, event in enumerate(events, start=1):
            event_identifier = (
                event.get("event_code_suffix")
                or event.get("event_code")
                or f"round-{current_state.round_no}-event-{event_index}"
            )
            event_node_id = f"event:{event_identifier}"
            if event_node_id in node_map:
                continue
            event_node = {
                "id": event_node_id,
                "label": event.get("title") or event_identifier,
                "type": event.get("event_type") or "simulation_event",
                "attrs": {
                    "round_no": event.get("round_no", current_state.round_no),
                    "event_type": event.get("event_type", "simulation_event"),
                    "decision_source": (event.get("payload_json") or {}).get("decision_source"),
                    "decision_summary": (event.get("payload_json") or {}).get("decision_summary"),
                },
            }
            nodes.append(event_node)
            node_map[event_node_id] = event_node
            for related_entity_id in event.get("related_entity_ids") or []:
                event_edge_id = f"involves:{event_node_id}:{related_entity_id}"
                semantic_key = _edge_semantic_key(event_node_id, related_entity_id, "involves")
                if event_edge_id in edge_map or semantic_key in edge_semantic_map:
                    continue
                new_edge = {
                    "id": event_edge_id,
                    "source": event_node_id,
                    "target": related_entity_id,
                    "type": "involves",
                    "weight": 1.0,
                    "attrs": {"source_type": "simulation_event"},
                }
                edges.append(new_edge)
                edge_map[event_edge_id] = new_edge
                edge_semantic_map[semantic_key] = new_edge

        return graph_snapshot
