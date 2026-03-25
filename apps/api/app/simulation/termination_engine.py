from __future__ import annotations


class TerminationEngine:
    def should_stop(
        self,
        *,
        current_round: int,
        max_rounds: int,
        accepted_action_count: int,
        information_gain: dict,
        scenario_template: dict,
    ) -> tuple[bool, str]:
        if current_round >= max_rounds:
            return True, "max_rounds_reached"

        if accepted_action_count == 0:
            return True, "no_valid_actions"

        min_information_gain = int((scenario_template.get("termination_rules") or {}).get("min_information_gain", 0))
        if int(information_gain.get("new_information_count", 0)) <= min_information_gain:
            return True, "no_new_information"

        goal_metric = (scenario_template.get("termination_rules") or {}).get("goal_metric")
        goal_threshold = (scenario_template.get("termination_rules") or {}).get("goal_threshold")
        if goal_metric and goal_threshold is not None:
            metric_value = float(information_gain.get("current_metrics", {}).get(goal_metric, 0))
            if metric_value >= float(goal_threshold):
                return True, "goal_reached"

        return False, "completed"
