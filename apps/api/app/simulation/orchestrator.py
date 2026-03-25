from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import asdict

from app.models.branch import HypothesisBranch
from app.models.simulation import WorldState
from app.models.timeline import TimelineEvent
from app.simulation.branch_engine import BranchEngine
from app.simulation.decision_engine import DecisionEngine
from app.simulation.event_engine import EventEngine
from app.simulation.graph_judge_engine import GraphJudgeEngine
from app.simulation.rule_engine import RuleEngine
from app.simulation.schemas import SimulationRunConfig
from app.simulation.schemas import SimulationStepResult
from app.simulation.schemas import WorldStateSnapshot
from app.simulation.state_updater import StateUpdater
from app.simulation.scenario_templates import get_scenario_template


class SimulationOrchestrator:
    def __init__(self) -> None:
        self.decision_engine = DecisionEngine()
        self.rule_engine = RuleEngine()
        self.event_engine = EventEngine()
        self.graph_judge_engine = GraphJudgeEngine()
        self.state_updater = StateUpdater()
        self.branch_engine = BranchEngine()

    def run(
        self,
        *,
        project_id: uuid.UUID,
        run_id: uuid.UUID,
        config: SimulationRunConfig,
        agents: list,
        entities: list,
        relationships: list,
        event_callback: Callable[[dict], None] | None = None,
    ) -> tuple[list[WorldState], list[TimelineEvent], list[HypothesisBranch], dict]:
        current_state = self._initial_state(config=config, agents=agents, entities=entities, relationships=relationships)
        world_state_rows: list[WorldState] = []
        timeline_rows: list[TimelineEvent] = []
        branch_rows: list[HypothesisBranch] = []
        recent_events_for_observation: list[dict] = []
        agents_by_id = {str(agent.id): agent for agent in agents}
        total_accepted_actions = 0
        decision_source_counts: dict[str, int] = {}
        round_summaries: list[dict] = []

        for _ in range(config.max_rounds):
            round_no = current_state.round_no
            if event_callback:
                event_callback(
                    {
                        "type": "round_started",
                        "round_no": round_no,
                        "state": current_state.to_dict(),
                    }
                )
            decision_results = self.decision_engine.plan(
                agents=agents,
                world_state=current_state,
                recent_events=recent_events_for_observation,
                intervention_context=config.intervention_context,
                use_llm_plan=config.use_llm_plan,
                use_llm_reflection=config.use_llm_reflection,
            )
            if event_callback:
                event_callback(
                    {
                        "type": "decision_results",
                        "round_no": round_no,
                        "decisions": [
                            {
                                "agent_id": result.agent_id,
                                "summary": result.decision_summary,
                                "selected_action_type": result.selected_action_type,
                                "rationale": result.decision_rationale,
                                "priority_score": result.priority_score,
                                "risk_score": result.risk_score,
                                "notes": result.reflection_notes,
                                "candidate_actions": [action.to_dict() for action in result.candidate_actions],
                            }
                            for result in decision_results
                        ],
                    }
                )
            candidate_actions = [
                action
                for result in decision_results
                for action in result.candidate_actions
            ]
            decision_results_by_agent = {result.agent_id: result for result in decision_results}
            rule_result = self.rule_engine.filter(
                candidate_actions=candidate_actions,
                world_state=current_state,
                agents_by_id=agents_by_id,
            )
            events = self.event_engine.generate_events(
                scenario_type=config.scenario_type,
                accepted_actions=rule_result.accepted_actions,
                decision_results_by_agent=decision_results_by_agent,
                round_no=round_no,
                agents_by_id=agents_by_id,
                intervention_context=config.intervention_context,
                rule_notes=rule_result.conflict_notes,
            )
            graph_updates = self.graph_judge_engine.evaluate(
                graph_snapshot=current_state.graph_snapshot,
                accepted_actions=rule_result.accepted_actions,
                events=events,
                agents_by_id=agents_by_id,
                use_llm=config.use_llm_graph_judge,
            )

            event_rows = [
                TimelineEvent(
                    id=uuid.uuid4(),
                    project_id=project_id,
                    run_id=run_id,
                    event_code=f"sim_{str(run_id).replace('-', '')[:8]}_{event['event_code_suffix']}",
                    event_type=event["event_type"],
                    title=event["title"],
                    description=event["description"],
                    happened_at_label=f"第{round_no}轮",
                    round_no=round_no,
                    importance_score=event["importance_score"],
                    related_entity_ids=event["related_entity_ids"],
                    payload_json=event["payload_json"],
                )
                for event in events
            ]
            timeline_rows.extend(event_rows)

            next_state = self.state_updater.update(
                current_state=current_state,
                accepted_actions=rule_result.accepted_actions,
                events=events,
                agents=agents,
                scenario_type=config.scenario_type,
                decision_results=decision_results,
                graph_updates=graph_updates,
            )
            next_state.recent_event_ids = [str(item.id) for item in event_rows]
            round_summary = self._build_round_summary(
                round_no=round_no,
                decision_results=decision_results,
                accepted_actions=rule_result.accepted_actions,
                graph_updates=graph_updates,
                next_state=next_state,
                events=events,
            )
            round_summaries.append(round_summary)

            state_row = WorldState(
                id=uuid.uuid4(),
                project_id=project_id,
                run_id=run_id,
                round_no=round_no,
                snapshot_json=next_state.to_dict(),
                state_hash=f"run-{run_id}-round-{round_no}",
                is_checkpoint=True,
            )
            world_state_rows.append(state_row)

            branch_result = self.branch_engine.evaluate(
                scenario_type=config.scenario_type,
                world_state=next_state,
                events=events,
                branch_threshold=config.branch_threshold,
                intervention_context=config.intervention_context,
            )
            if branch_result.should_branch and config.branching_enabled:
                for branch in branch_result.branches:
                    branch_rows.append(
                        HypothesisBranch(
                            id=uuid.uuid4(),
                            project_id=project_id,
                            run_id=run_id,
                            source_state_id=state_row.id,
                            branch_name=branch.branch_name,
                            trigger_type=branch.trigger_type,
                            trigger_round_no=round_no,
                            trigger_reason=branch.trigger_reason,
                            probability_score=branch.probability_score,
                            risk_score=branch.risk_score,
                            branch_status="generated",
                            branch_summary=branch.branch_summary,
                        )
                    )
            if event_callback:
                event_callback(
                    {
                        "type": "round_completed",
                        "round_no": round_no,
                        "accepted_actions": [item.to_dict() for item in rule_result.accepted_actions],
                        "events": events,
                        "graph_updates": {
                            "source_method": getattr(graph_updates, "source_method", "rule_graph_judge"),
                            "new_nodes": [asdict(item) for item in graph_updates.new_nodes],
                            "new_edges": [asdict(item) for item in graph_updates.new_edges],
                            "updated_edges": [asdict(item) for item in graph_updates.updated_edges],
                            "rejected_updates": graph_updates.rejected_updates,
                            "notes": graph_updates.notes,
                        },
                        "state": next_state.to_dict(),
                        "round_summary": round_summary,
                        "branches": [
                            {
                                "branch_name": item.branch_name,
                                "trigger_type": item.trigger_type,
                                "trigger_reason": item.trigger_reason,
                                "probability_score": item.probability_score,
                                "risk_score": item.risk_score,
                                "branch_summary": item.branch_summary,
                            }
                            for item in branch_result.branches
                        ],
                    }
                )

            step_result = SimulationStepResult(
                round_no=round_no,
                decision_results=decision_results,
                accepted_actions=rule_result.accepted_actions,
                events=events,
                next_state=next_state,
                graph_updates=graph_updates,
                branches=branch_result.branches,
            )
            total_accepted_actions += len(step_result.accepted_actions)
            for action in step_result.accepted_actions:
                decision_source_counts[action.decision_source] = decision_source_counts.get(action.decision_source, 0) + 1
            recent_events_for_observation = [
                {
                    "event_code": row.event_code,
                    "title": row.title,
                    "description": row.description,
                    "round_no": row.round_no,
                }
                for row in event_rows
            ]
            current_state = next_state

        latest_decisions = [
            {
                "agent_id": result.agent_id,
                "summary": result.decision_summary,
                "selected_action_type": result.selected_action_type,
                "rationale": result.decision_rationale,
                "priority_score": result.priority_score,
                "risk_score": result.risk_score,
                "plan_source_method": result.plan_source_method,
                "reflection_source_method": result.reflection_source_method,
                "notes": result.reflection_notes,
            }
            for result in decision_results
        ]
        summary = {
            "total_rounds": config.max_rounds,
            "total_events": len(timeline_rows),
            "agent_count": len(agents),
            "accepted_action_count": total_accepted_actions,
            "generated_branch_count": len(branch_rows),
            "decision_source_counts": decision_source_counts,
            "llm_usage": {
                "plan": "real_llm" if config.use_llm_plan else "template_fallback",
                "reflection": "real_llm" if config.use_llm_reflection else "template_fallback",
                "graph_judge": "real_llm" if config.use_llm_graph_judge else "template_fallback",
            },
            "latest_decisions": latest_decisions,
            "round_summaries": round_summaries,
        }
        if event_callback:
            event_callback({"type": "simulation_completed", "summary": summary})
        return world_state_rows, timeline_rows, branch_rows, summary

    def _initial_state(self, *, config: SimulationRunConfig, agents: list, entities: list, relationships: list) -> WorldStateSnapshot:
        template = get_scenario_template(config.scenario_type)
        metrics = {"active_agents": len(agents), "scenario_type": config.scenario_type, "tension_level": 0.1}
        metrics.update(template.get("initial_metrics", {}))

        graph_snapshot = {
            "nodes": [
                {
                    "id": str(entity.id),
                    "label": entity.name,
                    "type": entity.entity_type,
                    "attrs": {
                        **(entity.attrs_json or {}),
                        "entity_code": entity.entity_code,
                        "summary": entity.summary,
                    },
                }
                for entity in entities
            ],
            "edges": [
                {
                    "id": str(relationship.id),
                    "source": str(relationship.from_entity_id),
                    "target": str(relationship.to_entity_id),
                    "type": relationship.relation_type,
                    "weight": relationship.weight,
                    "attrs": dict(relationship.attrs_json or {}),
                }
                for relationship in relationships
            ],
        }

        return WorldStateSnapshot(
            round_no=1,
            agent_states=[
                {
                    "agent_id": str(agent.id),
                    "entity_id": str(agent.entity_id),
                    "role_type": agent.role_type,
                    "pressure_level": 0.15,
                    "knowledge_score": 0.1,
                    "last_actions": [],
                }
                for agent in agents
            ],
            entity_states=[
                {
                    "entity_id": str(agent.entity_id),
                    "role_type": agent.role_type,
                    "exposure_score": 0.1,
                    "last_round_visible": False,
                }
                for agent in agents
            ],
            graph_snapshot=graph_snapshot,
            metrics=metrics,
        )

    def _build_round_summary(
        self,
        *,
        round_no: int,
        decision_results: list,
        accepted_actions: list,
        graph_updates,
        next_state: WorldStateSnapshot,
        events: list[dict],
    ) -> dict:
        agent_summaries = [
            {
                "agent_id": result.agent_id,
                "summary": result.decision_summary,
                "selected_action_type": result.selected_action_type,
                "rationale": result.decision_rationale,
                "priority_score": result.priority_score,
                "risk_score": result.risk_score,
                "plan_source_method": result.plan_source_method,
                "reflection_source_method": result.reflection_source_method,
                "notes": result.reflection_notes,
            }
            for result in decision_results
        ]
        return {
            "round_no": round_no,
            "agent_count": len(decision_results),
            "accepted_action_count": len(accepted_actions),
            "event_count": len(events),
            "created_graph_nodes": len(getattr(graph_updates, "new_nodes", [])),
            "created_graph_edges": len(getattr(graph_updates, "new_edges", [])),
            "updated_graph_edges": len(getattr(graph_updates, "updated_edges", [])),
            "graph_judge_source_method": getattr(graph_updates, "source_method", "rule_graph_judge"),
            "graph_judge_notes": list(getattr(graph_updates, "notes", [])),
            "key_metrics": dict(next_state.metrics),
            "agent_summaries": agent_summaries,
            "narrative_summary": (
                f"第{round_no}轮共执行{len(accepted_actions)}个动作，"
                f"生成{len(events)}个事件，"
                f"新增{len(getattr(graph_updates, 'new_nodes', []))}个节点和"
                f"{len(getattr(graph_updates, 'new_edges', []))}条边。"
            ),
        }
