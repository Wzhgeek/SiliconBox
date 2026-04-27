from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from app.agents.contracts import PlotDevelopmentOutput
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_plot_development_prompt
from app.simulation.schemas import TimelineEventPayload

if TYPE_CHECKING:
    from app.simulation.schemas import WorldStateSnapshot


class PlotDevelopmentEngine:
    """Generates external plot-advancing events when the simulation is stagnant.

    Instead of trying to change agent behavior, this engine injects new information
    into the system — new witnesses, new evidence, external interventions — that
    creates new graph nodes and edges visible to agents in subsequent rounds.
    """

    def generate(
        self,
        *,
        current_state: WorldStateSnapshot,
        round_no: int,
        recent_events: list[dict],
        project_id: uuid.UUID | None = None,
        llm_mode: str | None = None,
    ) -> list[dict]:
        """Generate plot development events by calling the LLM.

        Returns events in the same format as EventEngine.generate_events().
        These events will be processed by graph_judge, creating new nodes/edges
        that agents can see in the next round.
        """
        if project_id is None:
            return []

        stagnation_rounds = int(
            (current_state.metrics or {}).get("stagnation_rounds", 0)
        )
        scenario_type = str(
            (current_state.metrics or {}).get("scenario_type", "case_reasoning")
        )

        prompt = build_plot_development_prompt(
            graph_snapshot=current_state.graph_snapshot,
            stagnation_rounds=stagnation_rounds,
            recent_events=recent_events,
            round_no=round_no,
            scenario_type=scenario_type,
        )

        try:
            llm_result = invoke_structured_json_with_raw(
                PlotDevelopmentOutput,
                prompt,
                task="plot_development",
                project_id=project_id,
                mode=llm_mode,
            )
            parsed = llm_result.parsed
        except Exception:
            return []

        if not parsed.events:
            return []

        # Build entity name→ID lookup from the graph snapshot to resolve LLM output (fix 8)
        entity_name_to_id: dict[str, str] = {}
        for node in (current_state.graph_snapshot or {}).get("nodes", []):
            label = (node.get("label") or "").strip()
            node_id = (node.get("id") or "").strip()
            if label and node_id:
                entity_name_to_id[label] = node_id
                entity_name_to_id[label.lower()] = node_id

        events: list[dict] = []
        for index, plot_event in enumerate(parsed.events, start=1):
            event_type = plot_event.event_type or "external_clue"
            payload = TimelineEventPayload(
                source_method="plot_development_engine",
                actor_role="system",
                action_type="plot_development",
                decision_source="llm",
                plan_source_method="real_llm",
                reflection_source_method="real_llm",
                llm_error=None,
                decision_summary=plot_event.title,
                decision_rationale=parsed.rationale,
                selected_action_type="plot_development",
                priority_score=plot_event.importance_score,
                risk_score=0.0,
                utterance=None,
                information_share=[],
                dialogue_transcript=[],
                reflection_notes=[f"plot_development_rationale:{parsed.rationale}"],
                llm_raw_plan={},
                llm_raw_reflection={},
                interaction_session_refs=[],
                intervention_context={},
                rule_notes=["plot_development_event"],
            )
            # Resolve LLM-provided entity references to actual entity IDs
            resolved_ids: list[str] = []
            for eid in (plot_event.related_entity_ids or []):
                if _looks_like_uuid(eid):
                    resolved_ids.append(eid)
                elif eid in entity_name_to_id:
                    resolved_ids.append(entity_name_to_id[eid])
                elif eid.lower() in entity_name_to_id:
                    resolved_ids.append(entity_name_to_id[eid.lower()])
            events.append(
                {
                    "event_code_suffix": f"pd_{round_no:02d}_{index:02d}",
                    "event_type": event_type,
                    "title": plot_event.title,
                    "description": plot_event.description,
                    "round_no": round_no,
                    "importance_score": round(
                        min(0.95, max(0.3, plot_event.importance_score)), 2
                    ),
                    "related_entity_ids": resolved_ids or list(plot_event.related_entity_ids or []),
                    "payload_json": payload.to_dict(),
                }
            )

        return events


def _looks_like_uuid(value: str) -> bool:
    """Check if a string looks like a UUID (8-4-4-4-12 hex pattern)."""
    if len(value) != 36:
        return False
    parts = value.split("-")
    if len(parts) != 5:
        return False
    for part in parts:
        for ch in part:
            if ch not in "0123456789abcdefABCDEF":
                return False
    return True
