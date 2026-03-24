from __future__ import annotations

from app.simulation.schemas import WorldStateSnapshot


class StateUpdater:
    def update(
        self,
        *,
        current_state: WorldStateSnapshot,
        accepted_actions: list,
        events: list[dict],
        agents: list,
        scenario_type: str,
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
            if action.action_type in {"collect", "verify", "question"}:
                metrics["investigation_progress"] = metrics.get("investigation_progress", 0) + 1
                tension_delta += 0.06
            if action.action_type in {"hide", "deny", "withhold"}:
                metrics["suspicion_score"] = round(min(1.0, metrics.get("suspicion_score", 0.0) + 0.07), 2)
                tension_delta += 0.04
            if action.action_type in {"speak", "clarify", "respond"}:
                disclosure_delta += 0.12
            if action.action_type in {"amplify", "spread"}:
                metrics["attention_level"] = metrics.get("attention_level", 0) + 2
                metrics["public_sentiment"] = round(min(1.0, metrics.get("public_sentiment", 0.0) + 0.08), 2)

        if scenario_type == "social_opinion":
            metrics["public_sentiment"] = round(min(1.0, metrics.get("public_sentiment", 0.0) + disclosure_delta), 2)
            metrics["attention_level"] = metrics.get("attention_level", 0) + len(events)
        else:
            metrics["investigation_progress"] = metrics.get("investigation_progress", 0) + len(
                [action for action in accepted_actions if action.action_type in {"collect", "verify", "question"}]
            )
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
                "to_entity_id": action.target_entity_id,
                "action_type": action.action_type,
                "impact": "trust_up" if action.action_type in {"speak", "clarify", "respond"} else "pressure_up",
            }
            for action in accepted_actions
            if action.target_entity_id
        ]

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
            active_variables=active_variables[-8:],
            recent_event_ids=[],
            metrics=metrics,
            branch_source=current_state.branch_source,
        )
