from __future__ import annotations

from app.simulation.schemas import WorldStateSnapshot
from app.services.graph_dedup import graph_edge_fingerprint
from app.services.graph_dedup import graph_node_fingerprint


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
            agent_action_map.setdefault(action.actor_agent_id, []).append(action)

        tension_delta = 0.0
        disclosure_delta = 0.0
        for action in accepted_actions:
            at = action.action_type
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
            # investigation_progress 已在上方按动作类型累计，避免重复叠加导致“虚假加速”。
            metrics["witness_cooperation"] = round(min(1.0, metrics.get("witness_cooperation", 0.15) + disclosure_delta), 2)

        metrics["tension_level"] = round(min(1.0, metrics.get("tension_level", 0.1) + tension_delta), 2)

        previous_agent_state_map = {
            item["agent_id"]: item
            for item in current_state.agent_states
            if item.get("agent_id")
        }
        agent_states = []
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
            agent_states.append(
                {
                    "agent_id": agent_id,
                    "entity_id": str(agent.entity_id),
                    "role_type": agent.role_type,
                    "last_round_action_count": len(actions),
                    "last_actions": last_action_types,
                    "pressure_level": pressure,
                    "knowledge_score": knowledge,
                    "selected_action": last_action_types[0] if last_action_types else None,
                }
            )

        entity_states = []
        for agent in agents:
            matching_actions = agent_action_map.get(str(agent.id), [])
            exposure = 0.0
            if agent.role_type == "suspect":
                exposure = min(1.0, 0.2 + 0.12 * len([a for a in accepted_actions if a.action_type in {"collect", "verify", "question"}]))
            elif agent.role_type == "witness":
                exposure = min(1.0, 0.15 + 0.15 * len([a for a in matching_actions if a.action_type == "speak"]))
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

        graph_snapshot = self._update_graph_snapshot(
            current_state=current_state,
            accepted_actions=accepted_actions,
            events=events,
            entity_states=entity_states,
            agent_states=agent_states,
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
        relationship_deltas: list[dict],
        graph_updates,
    ) -> dict:
        source = current_state.graph_snapshot or {"nodes": [], "edges": [], "metadata": {}}
        nodes = list(source.get("nodes") or [])
        edges = list(source.get("edges") or [])
        metadata = dict(source.get("metadata") or {})
        graph_snapshot = {"nodes": nodes, "edges": edges, "metadata": metadata}

        node_map = {item["id"]: item for item in nodes if item.get("id")}
        node_fp_map = {
            graph_node_fingerprint(
                node_type=item.get("type"),
                label=item.get("label"),
                attrs=dict(item.get("attrs") or {}),
            ): item
            for item in nodes
            if item.get("id")
        }
        for entity_state in entity_states:
            node = node_map.get(entity_state["entity_id"])
            if node is None:
                continue
            attrs = dict(node.get("attrs") or {})
            attrs["dynamic_state"] = entity_state
            matching_agent_state = next((item for item in agent_states if item.get("entity_id") == entity_state["entity_id"]), None)
            if matching_agent_state:
                attrs["agent_state"] = matching_agent_state
            node["attrs"] = attrs

        edge_map = {item["id"]: item for item in edges if item.get("id")}
        edge_fp_map = {
            graph_edge_fingerprint(
                source=item.get("source"),
                target=item.get("target"),
                edge_type=item.get("type"),
            ): item
            for item in edges
            if item.get("id")
        }
        for delta_index, delta in enumerate(relationship_deltas, start=1):
            source = delta.get("from_entity_id")
            target = delta.get("to_entity_id")
            if not source or not target:
                continue
            impact = delta.get("impact") or "dynamic"
            edge_id = f"dynamic:{source}:{target}:{impact}"
            existing = edge_map.get(edge_id)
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
                "source": source,
                "target": target,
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

        if graph_updates is not None:
            for node in getattr(graph_updates, "new_nodes", []):
                node_fp = graph_node_fingerprint(node_type=node.node_type, label=node.label, attrs=dict(node.attrs or {}))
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
                edge_fp = graph_edge_fingerprint(
                    source=edge.source,
                    target=edge.target,
                    edge_type=edge.edge_type,
                )
                existing_edge = edge_map.get(edge.edge_id) or edge_fp_map.get(edge_fp)
                graph_edge = {
                    "id": (existing_edge or {}).get("id") or edge.edge_id,
                    "source": edge.source,
                    "target": edge.target,
                    "type": edge.edge_type,
                    "weight": edge.weight,
                    "attrs": dict(edge.attrs or {}),
                }
                if existing_edge is not None:
                    existing_edge.update(graph_edge)
                    continue
                edges.append(graph_edge)
                edge_map[graph_edge["id"]] = graph_edge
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
            if event_node_id not in node_map:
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
                if event_edge_id in edge_map:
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

        return graph_snapshot
