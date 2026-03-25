from __future__ import annotations

from app.simulation.schemas import CandidateAction
from app.simulation.schemas import RuleCheckResult
from app.simulation.schemas import WorldStateSnapshot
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
        investigation_progress = float(world_state.metrics.get("investigation_progress", 0))
        public_sentiment = float(world_state.metrics.get("public_sentiment", 0))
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

            if (
                rule_flags.get("witness_requires_progress_to_speak")
                and agent.role_type == "witness"
                and action.action_type == "speak"
                and investigation_progress < 1
            ):
                rejected_actions.append({"action": action.to_dict(), "reason": "witness_not_ready_to_speak"})
                continue

            if (
                agent.role_type == "suspect"
                and action.action_type == "hide"
                and investigation_progress >= float(rule_flags.get("suspect_hide_window_closes_at_progress", 4))
            ):
                rejected_actions.append({"action": action.to_dict(), "reason": "suspect_hide_window_closed"})
                continue

            if (
                scenario_type == "social_opinion"
                and agent.role_type == "official"
                and action.action_type == "respond"
                and public_sentiment < float(rule_flags.get("official_response_min_sentiment", 0.15))
            ):
                rejected_actions.append({"action": action.to_dict(), "reason": "response_too_early"})
                continue

            if role_actions_in_round.get(agent.role_type, 0) >= int(role_quota.get(agent.role_type, 2)):
                rejected_actions.append({"action": action.to_dict(), "reason": "role_round_quota_reached"})
                continue

            dedupe_key = (action.actor_agent_id, action.action_type)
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
