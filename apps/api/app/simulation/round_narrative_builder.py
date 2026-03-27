from __future__ import annotations

from app.simulation.scenario_adapters import get_scenario_adapter


class RoundNarrativeBuilder:
    def build(
        self,
        *,
        scenario_type: str,
        round_no: int,
        agent_summaries: list[dict],
        accepted_action_count: int,
        event_count: int,
        graph_change_explanation: dict,
        information_gain: dict,
    ) -> str:
        return get_scenario_adapter(scenario_type).round_narrative(
            round_no=round_no,
            agent_summaries=agent_summaries,
            accepted_action_count=accepted_action_count,
            event_count=event_count,
            graph_change_explanation=graph_change_explanation,
            information_gain=information_gain,
        )
