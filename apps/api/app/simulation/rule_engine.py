from __future__ import annotations

from app.simulation.schemas import CandidateAction
from app.simulation.schemas import RuleCheckResult
from app.simulation.schemas import WorldStateSnapshot
from app.simulation.scenario_adapters import get_scenario_adapter
from app.simulation.scenario_templates import get_scenario_template


class RuleEngine:
    def filter(
        self,
        *,
        candidate_actions: list[CandidateAction],
        world_state: WorldStateSnapshot,
        agents_by_id: dict[str, object],
    ) -> RuleCheckResult:
        accepted_actions: list[CandidateAction] = []
        rejected_actions: list[dict] = []
        seen_actor_actions: set[tuple[str, str]] = set()
        role_actions_in_round: dict[str, int] = {}
        round_no = world_state.round_no
        scenario_type = world_state.metrics.get("scenario_type", "case_reasoning")
        adapter = get_scenario_adapter(scenario_type)
        template = get_scenario_template(scenario_type)
        role_quota = template.get("role_round_quota", {})
        rule_flags = template.get("rule_flags", {})

        for action in sorted(candidate_actions, key=lambda item: item.confidence, reverse=True):
            agent = agents_by_id.get(action.actor_agent_id)
            if agent is None:
                rejected_actions.append({"action": action.to_dict(), "reason": "unknown_agent"})
                continue

            if action.action_type not in (agent.action_space_json or []):
                rejected_actions.append({"action": action.to_dict(), "reason": "action_not_allowed"})
                continue

            if action.target_event_id and action.target_event_id not in (agent.knowledge_scope_json or []):
                rejected_actions.append({"action": action.to_dict(), "reason": "target_event_not_visible"})
                continue

            if action.action_type in {"verify", "question"} and round_no > 1 and not world_state.recent_event_ids:
                rejected_actions.append({"action": action.to_dict(), "reason": "no_recent_events_to_verify"})
                continue

            adapter_rejection = adapter.should_reject_action(
                action=action,
                agent=agent,
                world_state=world_state,
                rule_flags=rule_flags,
            )
            if adapter_rejection:
                rejected_actions.append({"action": action.to_dict(), "reason": adapter_rejection})
                continue

            if role_actions_in_round.get(agent.role_type, 0) >= int(role_quota.get(agent.role_type, 2)):
                rejected_actions.append({"action": action.to_dict(), "reason": "role_round_quota_reached"})
                continue

            dedupe_key = (action.actor_agent_id, action.action_type, action.target_entity_id or "")
            if dedupe_key in seen_actor_actions:
                rejected_actions.append({"action": action.to_dict(), "reason": "duplicate_actor_action"})
                continue

            seen_actor_actions.add(dedupe_key)
            role_actions_in_round[agent.role_type] = role_actions_in_round.get(agent.role_type, 0) + 1
            accepted_actions.append(action)

        conflict_notes = [item["reason"] for item in rejected_actions[:8]]
        if world_state.metrics.get("active_agents", 0) == 0:
            conflict_notes.append("no_active_agents_in_world_state")

        return RuleCheckResult(
            accepted_actions=accepted_actions,
            rejected_actions=rejected_actions,
            conflict_notes=conflict_notes,
        )
