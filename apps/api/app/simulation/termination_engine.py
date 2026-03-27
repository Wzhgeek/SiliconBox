from __future__ import annotations

from app.simulation.scenario_adapters import get_scenario_adapter


class TerminationEngine:
    def should_stop(
        self,
        *,
        current_round: int,
        max_rounds: int,
        accepted_action_count: int,
        information_gain: dict,
        scenario_template: dict,
        scenario_type: str | None = None,
    ) -> tuple[bool, str]:
        if current_round >= max_rounds:
            return True, "max_rounds_reached"

        if accepted_action_count == 0:
            return True, "no_valid_actions"

        # 信息增益检查：仅在已跑过半数轮次后才因信息增益不足而终止
        min_information_gain = int((scenario_template.get("termination_rules") or {}).get("min_information_gain", 0))
        if min_information_gain >= 0 and current_round >= max(2, max_rounds // 2):
            if int(information_gain.get("new_information_count", 0)) <= min_information_gain:
                return True, "no_new_information"

        if scenario_type:
            adapter_result = get_scenario_adapter(scenario_type).should_stop(
                current_round=current_round,
                max_rounds=max_rounds,
                accepted_action_count=accepted_action_count,
                information_gain=information_gain,
            )
            if adapter_result is not None:
                return adapter_result

        goal_metric = (scenario_template.get("termination_rules") or {}).get("goal_metric")
        goal_threshold = (scenario_template.get("termination_rules") or {}).get("goal_threshold")
        if goal_metric and goal_threshold is not None:
            metric_value = float(information_gain.get("current_metrics", {}).get(goal_metric, 0))
            if metric_value >= float(goal_threshold):
                return True, "goal_reached"

        return False, "completed"
