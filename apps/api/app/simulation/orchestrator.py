from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from time import perf_counter

from app.models.branch import HypothesisBranch
from app.models.simulation import WorldState
from app.models.timeline import TimelineEvent
from app.simulation.branch_engine import BranchEngine
from app.simulation.decision_engine import DecisionEngine
from app.simulation.event_engine import EventEngine
from app.simulation.graph_judge_engine import GraphJudgeEngine
from app.simulation.interaction_engine import InteractionEngine
from app.simulation.plot_development_engine import PlotDevelopmentEngine
from app.simulation.round_narrative_builder import RoundNarrativeBuilder
from app.simulation.rule_engine import RuleEngine
from app.simulation.schemas import SimulationRunConfig
from app.simulation.schemas import SimulationStepResult
from app.simulation.schemas import WorldStateSnapshot
from app.simulation.schemas import GraphJudgeResult
from app.simulation.state_updater import StateUpdater
from app.simulation.scenario_templates import get_scenario_template
from app.simulation.termination_engine import TerminationEngine
from app.simulation.neo4j_sync import sync_graph_to_neo4j
from app.agents.contracts import CaseConclusionOutput
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_case_conclusion_prompt
from app.services.graph_dedup import normalize_text as _cached_normalize_text

logger = logging.getLogger(__name__)


class SimulationOrchestrator:
    def __init__(self) -> None:
        self.decision_engine = DecisionEngine()
        self.rule_engine = RuleEngine()
        self.event_engine = EventEngine()
        self.graph_judge_engine = GraphJudgeEngine()
        self.interaction_engine = InteractionEngine()
        self.plot_dev_engine = PlotDevelopmentEngine()
        self.state_updater = StateUpdater()
        self.branch_engine = BranchEngine()
        self.round_narrative_builder = RoundNarrativeBuilder()
        self.termination_engine = TerminationEngine()
        self._neo4j_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="neo4j_sync")
        self._plot_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="plot_dev")

    def run(
        self,
        *,
        project_id: uuid.UUID,
        run_id: uuid.UUID,
        config: SimulationRunConfig,
        agents: list,
        entities: list,
        relationships: list,
        llm_mode: str = "balanced",
        event_callback: Callable[[dict], None] | None = None,
        is_cancelled_cb: Callable[[], bool] | None = None,
    ) -> tuple[list[WorldState], list[TimelineEvent], list[HypothesisBranch], dict]:
        current_state = self._initial_state(config=config, agents=agents, entities=entities, relationships=relationships)
        try:
            result = self._run_loop(
                config=config,
                agents=agents,
                entities=entities,
                relationships=relationships,
                project_id=project_id,
                run_id=run_id,
                llm_mode=llm_mode,
                event_callback=event_callback,
                current_state=current_state,
                is_cancelled_cb=is_cancelled_cb,
            )
        finally:
            self.decision_engine.shutdown()
            self._neo4j_executor.shutdown(wait=True)
            self._plot_executor.shutdown(wait=False)
        return result

    def _run_loop(
        self,
        *,
        config: SimulationRunConfig,
        agents: list,
        entities: list,
        relationships: list,
        project_id: uuid.UUID,
        run_id: uuid.UUID,
        llm_mode: str = "balanced",
        event_callback: Callable[[dict], None] | None = None,
        current_state: WorldStateSnapshot,
        is_cancelled_cb: Callable[[], bool] | None = None,
    ) -> tuple[list[WorldState], list[TimelineEvent], list[HypothesisBranch], dict]:
        world_state_rows: list[WorldState] = []
        timeline_rows: list[TimelineEvent] = []
        branch_rows: list[HypothesisBranch] = []
        recent_events_for_observation: list[dict] = []
        agents_by_id = {str(agent.id): agent for agent in agents}
        total_accepted_actions = 0
        decision_source_counts: dict[str, int] = {}
        round_summaries: list[dict] = []
        phase_timings = {
            "decision": 0,
            "rule": 0,
            "interaction": 0,
            "event": 0,
            "graph_judge": 0,
            "state_update": 0,
        }
        graph_update_source_counts: dict[str, int] = {}
        fallback_counts = {"plan": 0, "reflection": 0, "graph_judge": 0}
        scenario_template = get_scenario_template(config.scenario_type)
        termination_rules = dict((scenario_template.get("termination_rules") or {}))
        min_information_gain = int(termination_rules.get("min_information_gain", 0))
        low_gain_threshold = max(int(termination_rules.get("low_gain_threshold", max(min_information_gain, 1))), 2)
        low_gain_rounds_to_stop = max(int(termination_rules.get("low_gain_rounds_to_stop", 2)), 2)
        exploration_trigger_rounds = max(int(termination_rules.get("exploration_trigger_rounds", 1)), 1)
        consecutive_low_gain_rounds = 0
        max_consecutive_low_gain_rounds = 0
        evolution_memory = self._initialize_evolution_memory(current_state.graph_snapshot)
        agent_statement_history: dict[str, list[dict]] = {
            str(agent.id): [] for agent in agents
        }
        stop_reason = "completed"
        decision_results: list = []  # initialize for case where loop is skipped (cancellation)
        next_state = current_state
        for _ in range(config.max_rounds):
            # Check for user-initiated cancellation before processing the round
            if is_cancelled_cb is not None and is_cancelled_cb():
                stop_reason = "user_cancelled"
                break

            round_no = current_state.round_no
            if event_callback:
                try:
                    event_callback(
                        {
                            "type": "round_started",
                            "round_no": round_no,
                            "state": current_state.to_dict(),
                        }
                    )
                except Exception:
                    pass
            phase_started = perf_counter()
            decision_results = self.decision_engine.plan(
                agents=agents,
                world_state=current_state,
                recent_events=recent_events_for_observation,
                intervention_context=config.intervention_context,
                use_llm_plan=config.use_llm_plan,
                use_llm_reflection=config.use_llm_reflection,
                project_id=project_id,
                llm_mode=llm_mode,
            )
            phase_timings["decision"] += int((perf_counter() - phase_started) * 1000)
            if event_callback:
                try:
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
                except Exception:
                    pass
            candidate_actions = [
                action
                for result in decision_results
                for action in result.candidate_actions
            ]
            decision_results_by_agent = {result.agent_id: result for result in decision_results}
            phase_started = perf_counter()
            rule_result = self.rule_engine.filter(
                candidate_actions=candidate_actions,
                world_state=current_state,
                agents_by_id=agents_by_id,
            )
            phase_timings["rule"] += int((perf_counter() - phase_started) * 1000)

            # Early termination: if no valid actions, skip LLM-heavy phases
            skip_llm_phases = not rule_result.accepted_actions and not rule_result.conflict_notes
            if skip_llm_phases:
                logger.info("Round %d: no accepted actions, skipping interaction/event/graph phases", round_no)
                events = []
                graph_updates = GraphJudgeResult(source_method="skipped_no_actions")
                interaction_sessions = []
                plot_future = None
            else:
                phase_started = perf_counter()
                interaction_sessions = self.interaction_engine.build_sessions(
                    scenario_type=config.scenario_type,
                    round_no=round_no,
                    accepted_actions=rule_result.accepted_actions,
                    decision_results_by_agent=decision_results_by_agent,
                    agents_by_id=agents_by_id,
                    use_llm_dialogue=config.use_llm_plan,
                    project_id=project_id,
                    llm_mode=llm_mode,
                    agent_states=current_state.agent_states,
                )
                phase_timings["interaction"] += int((perf_counter() - phase_started) * 1000)
                phase_started = perf_counter()
                events = self.event_engine.generate_events(
                    scenario_type=config.scenario_type,
                    accepted_actions=rule_result.accepted_actions,
                    decision_results_by_agent=decision_results_by_agent,
                    round_no=round_no,
                    agents_by_id=agents_by_id,
                    interaction_sessions=interaction_sessions,
                    intervention_context=config.intervention_context,
                    rule_notes=rule_result.conflict_notes,
                )
                phase_timings["event"] += int((perf_counter() - phase_started) * 1000)

                # Inject plot development events when stagnation is detected,
                # breaking the loop by introducing new external information.
                # Pipeline: start LLM call in background while graph_judge runs.
                plot_future = None
                should_generate_plot = (
                    round_no > 1
                    and current_state.metrics.get("stagnation_rounds", 0) >= 1
                    and (config.use_llm_plan or config.use_llm_graph_judge)
                )
                if should_generate_plot:
                    plot_future = self._plot_executor.submit(
                        self.plot_dev_engine.generate,
                        current_state=current_state,
                        round_no=round_no,
                        recent_events=recent_events_for_observation,
                        project_id=project_id,
                        llm_mode=llm_mode,
                    )

                should_run_graph_judge = self._should_run_graph_judge(
                    accepted_actions=rule_result.accepted_actions,
                    events=events,
                )
                phase_started = perf_counter()
                graph_updates = self.graph_judge_engine.evaluate(
                    scenario_type=config.scenario_type,
                    graph_snapshot=current_state.graph_snapshot,
                    accepted_actions=rule_result.accepted_actions,
                    events=events,
                    agents_by_id=agents_by_id,
                    use_llm=(config.use_llm_graph_judge and should_run_graph_judge),
                    project_id=project_id,
                    mode=llm_mode,
                )
                phase_timings["graph_judge"] += int((perf_counter() - phase_started) * 1000)
                if not should_run_graph_judge:
                    graph_updates.source_method = "skipped_graph_judge"
                    graph_updates.notes.append("skipped:no_graph_material")

                # Collect plot development results (pipelined with graph_judge)
                if plot_future is not None:
                    try:
                        plot_events = plot_future.result(timeout=30)
                        if plot_events:
                            events.extend(plot_events)
                    except Exception as exc:
                        logger.warning("Plot development future failed: %s: %s", type(exc).__name__, exc)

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

            phase_started = perf_counter()
            next_state = self.state_updater.update(
                current_state=current_state,
                accepted_actions=rule_result.accepted_actions,
                events=events,
                agents=agents,
                scenario_type=config.scenario_type,
                decision_results=decision_results,
                interaction_sessions=interaction_sessions,
                graph_updates=graph_updates,
            )
            phase_timings["state_update"] += int((perf_counter() - phase_started) * 1000)

            # Sync graph snapshot to Neo4j asynchronously (non-blocking)
            if config.use_llm_plan or config.use_llm_graph_judge:
                try:
                    neo4j_snapshot = next_state.graph_snapshot
                    neo4j_project_id = str(project_id)
                    self._neo4j_executor.submit(sync_graph_to_neo4j, neo4j_snapshot, neo4j_project_id)
                except Exception:
                    logger.warning("Neo4j sync dispatch failed for round %d (non-blocking)", round_no)

            next_state.recent_event_ids = [str(item.id) for item in event_rows]
            round_summary = self._build_round_summary(
                round_no=round_no,
                decision_results=decision_results,
                accepted_actions=rule_result.accepted_actions,
                interaction_sessions=interaction_sessions,
                graph_updates=graph_updates,
                next_state=next_state,
                events=events,
                agents_by_id=agents_by_id,
                evolution_memory=evolution_memory,
            )
            information_gain = dict(round_summary.get("information_gain", {}))
            new_information_count = int(information_gain.get("new_information_count", 0))
            if new_information_count <= low_gain_threshold:
                consecutive_low_gain_rounds += 1
            else:
                consecutive_low_gain_rounds = 0
            max_consecutive_low_gain_rounds = max(max_consecutive_low_gain_rounds, consecutive_low_gain_rounds)
            exploration_mode = consecutive_low_gain_rounds >= exploration_trigger_rounds
            information_gain["consecutive_low_gain_rounds"] = consecutive_low_gain_rounds
            information_gain["low_gain_threshold"] = low_gain_threshold
            information_gain["exploration_mode"] = exploration_mode
            round_summary["information_gain"] = information_gain
            round_summary["stagnation_state"] = {
                "consecutive_low_gain_rounds": consecutive_low_gain_rounds,
                "low_gain_threshold": low_gain_threshold,
                "low_gain_rounds_to_stop": low_gain_rounds_to_stop,
                "exploration_mode": exploration_mode,
            }
            next_state.metrics["stagnation_rounds"] = consecutive_low_gain_rounds
            next_state.metrics["exploration_mode"] = exploration_mode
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
                try:
                    event_callback(
                        {
                            "type": "round_completed",
                            "round_no": round_no,
                            "accepted_actions": [item.to_dict() for item in rule_result.accepted_actions],
                            "interaction_sessions": [item.to_dict() for item in interaction_sessions],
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
                except Exception:
                    pass

            step_result = SimulationStepResult(
                round_no=round_no,
                decision_results=decision_results,
                accepted_actions=rule_result.accepted_actions,
                interaction_sessions=interaction_sessions,
                events=events,
                next_state=next_state,
                graph_updates=graph_updates,
                branches=branch_result.branches,
            )
            total_accepted_actions += len(step_result.accepted_actions)
            for action in step_result.accepted_actions:
                decision_source_counts[action.decision_source] = decision_source_counts.get(action.decision_source, 0) + 1
            graph_source = getattr(graph_updates, "source_method", "rule_graph_judge")
            graph_update_source_counts[graph_source] = graph_update_source_counts.get(graph_source, 0) + 1
            for result in decision_results:
                if getattr(result, "plan_source_method", "") != "real_llm":
                    fallback_counts["plan"] += 1
                if getattr(result, "reflection_source_method", "") != "real_llm":
                    fallback_counts["reflection"] += 1
            if graph_source != "real_llm_graph_judge":
                fallback_counts["graph_judge"] += 1

            # Cross-round statement history
            for result in decision_results:
                agent_id = result.agent_id
                utterance = getattr(result, "utterance", None)
                if utterance:
                    agent_statement_history.setdefault(agent_id, []).append({
                        "round_no": round_no,
                        "utterance": utterance,
                        "selected_action_type": result.selected_action_type,
                        "summary": result.decision_summary,
                    })
            # Prune statement history to prevent unbounded growth
            MAX_STATEMENT_HISTORY = 10
            for agent_id in agent_statement_history:
                history = agent_statement_history[agent_id]
                if len(history) > MAX_STATEMENT_HISTORY:
                    agent_statement_history[agent_id] = history[-MAX_STATEMENT_HISTORY:]

            # Build interaction transcript summaries for agent observation
            interaction_transcripts: list[dict] = []
            if interaction_sessions:
                for session in interaction_sessions:
                    transcript = []
                    for turn in getattr(session, "turns", []):
                        transcript.append({
                            "actor": getattr(turn, "actor_agent_id", ""),
                            "target": getattr(turn, "target_agent_id", ""),
                            "utterance": getattr(turn, "utterance", ""),
                            "intent": getattr(turn, "intent", "speak"),
                        })
                    interaction_transcripts.append({
                        "session_type": getattr(session, "session_type", ""),
                        "topic": getattr(session, "topic", ""),
                        "participant_ids": getattr(session, "participant_agent_ids", []),
                        "transcript": transcript,
                    })

            recent_events_for_observation = [
                {
                    "event_code": row.event_code,
                    "title": row.title,
                    "description": row.description,
                    "round_no": row.round_no,
                }
                for row in event_rows
            ]
            # Attach interaction transcripts so agents see dialogue outcomes
            if interaction_transcripts:
                recent_events_for_observation.append({
                    "event_code": f"interaction_{round_no:02d}",
                    "title": f"第{round_no}轮交互记录",
                    "description": f"包含{len(interaction_transcripts)}轮对话",
                    "round_no": round_no,
                    "interaction_transcripts": interaction_transcripts,
                    "statement_history": dict(agent_statement_history),
                })

            current_state = next_state
            should_stop, stop_reason = self.termination_engine.should_stop(
                current_round=round_no,
                max_rounds=config.max_rounds,
                accepted_action_count=len(step_result.accepted_actions),
                information_gain=round_summary.get("information_gain", {}),
                scenario_template=scenario_template,
                scenario_type=config.scenario_type,
                consecutive_low_gain_rounds=consecutive_low_gain_rounds,
            )
            if should_stop:
                break

        latest_decisions = [
            {
                "agent_id": result.agent_id,
                "display_name": self._agent_display_name(agents_by_id.get(result.agent_id)),
                "agent_label": self._agent_label(agents_by_id.get(result.agent_id)),
                "role_type": getattr(agents_by_id.get(result.agent_id), "role_type", None),
                "summary": result.decision_summary,
                "selected_action_type": result.selected_action_type,
                "rationale": result.decision_rationale,
                "priority_score": result.priority_score,
                "risk_score": result.risk_score,
                "plan_source_method": result.plan_source_method,
                "reflection_source_method": result.reflection_source_method,
                "notes": result.reflection_notes,
                "latest_utterance": result.utterance,
            }
            for result in decision_results
        ]
        summary = {
            "total_rounds": len(round_summaries),
            "total_events": len(timeline_rows),
            "agent_count": len(agents),
            "accepted_action_count": total_accepted_actions,
            "generated_branch_count": len(branch_rows),
            "decision_source_counts": decision_source_counts,
            "stop_reason": stop_reason,
            "llm_usage": {
                "plan": "real_llm" if config.use_llm_plan else "template_fallback",
                "reflection": "real_llm" if config.use_llm_reflection else "template_fallback",
                "graph_judge": "real_llm" if config.use_llm_graph_judge else "template_fallback",
            },
            "phase_timings_ms": phase_timings,
            "graph_update_source_counts": graph_update_source_counts,
            "fallback_counts": fallback_counts,
            "stagnation": {
                "low_gain_threshold": low_gain_threshold,
                "low_gain_rounds_to_stop": low_gain_rounds_to_stop,
                "exploration_trigger_rounds": exploration_trigger_rounds,
                "max_consecutive_low_gain_rounds": max_consecutive_low_gain_rounds,
            },
            "latest_decisions": latest_decisions,
            "round_summaries": round_summaries,
        }

        # ── Case conclusion generation (case_reasoning only) ──
        if config.scenario_type == "case_reasoning" and next_state is not None:
            try:
                entity_names: dict[str, str] = {}
                for n in (next_state.graph_snapshot or {}).get("nodes", []):
                    nid = n.get("id", "")
                    label = n.get("label", "")
                    if nid and label:
                        entity_names[nid] = label

                conclusion = invoke_structured_json_with_raw(
                    CaseConclusionOutput,
                    build_case_conclusion_prompt(
                        events_summary=[
                            {
                                "round_no": row.round_no,
                                "title": row.title,
                                "action_type": (row.payload_json or {}).get("selected_action_type"),
                                "payload_json": row.payload_json,
                            }
                            for row in timeline_rows
                        ],
                        graph_summary=next_state.graph_snapshot,
                        evidence_map=next_state.evidence_map or {},
                        agent_states=next_state.agent_states,
                        entity_names=entity_names,
                    ),
                    task="report_builder_executive",
                    project_id=project_id,
                    mode=config.llm_mode,
                    timeout=120,
                )
                if conclusion and conclusion.parsed:
                    parsed = conclusion.parsed
                    summary["case_conclusion"] = {
                        "prime_suspect": {
                            "entity_id": parsed.prime_suspect.entity_id,
                            "entity_name": parsed.prime_suspect.entity_name,
                            "suspicion_score": parsed.prime_suspect.suspicion_score,
                            "motive": parsed.prime_suspect.motive,
                            "opportunity": parsed.prime_suspect.opportunity,
                            "evidence_summary": parsed.prime_suspect.evidence_summary,
                        },
                        "alternative_suspects": [
                            {
                                "entity_id": s.entity_id,
                                "entity_name": s.entity_name,
                                "suspicion_score": s.suspicion_score,
                                "evidence_summary": s.evidence_summary,
                            }
                            for s in parsed.alternative_suspects
                        ],
                        "method_of_crime": parsed.method_of_crime,
                        "key_evidence_chain": parsed.key_evidence_chain,
                        "timeline_of_events": parsed.timeline_of_events,
                        "confidence_level": parsed.confidence_level,
                        "unsolved_questions": parsed.unsolved_questions,
                        "executive_summary": parsed.executive_summary,
                    }
            except Exception:
                logger.warning("Case conclusion generation failed (non-fatal)", exc_info=True)
                summary["case_conclusion"] = None

        if event_callback:
            try:
                event_callback({"type": "simulation_completed", "summary": summary})
            except Exception:
                pass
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
            evidence_map={},
        )

    def _build_round_summary(
        self,
        *,
        round_no: int,
        decision_results: list,
        accepted_actions: list,
        interaction_sessions: list,
        graph_updates,
        next_state: WorldStateSnapshot,
        events: list[dict],
        agents_by_id: dict[str, object],
        evolution_memory: dict[str, set[str]],
    ) -> dict:
        agent_summaries = [
            {
                "agent_id": result.agent_id,
                "display_name": self._agent_display_name(agents_by_id.get(result.agent_id)),
                "agent_label": self._agent_label(agents_by_id.get(result.agent_id)),
                "role_type": getattr(agents_by_id.get(result.agent_id), "role_type", None),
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
        event_briefs = [
            {
                "title": item.get("title"),
                "description": item.get("description"),
                "related_entity_ids": item.get("related_entity_ids", []),
            }
            for item in events[:6]
        ]
        graph_change_explanation = self._build_graph_change_explanation(
            graph_updates=graph_updates,
            accepted_actions=accepted_actions,
            events=events,
        )
        information_gain = self._build_information_gain(
            graph_updates=graph_updates,
            accepted_actions=accepted_actions,
            events=events,
            next_state=next_state,
            evolution_memory=evolution_memory,
        )
        narrative_summary = self.round_narrative_builder.build(
            scenario_type=self._scenario_type_from_metrics(next_state.metrics),
            round_no=round_no,
            agent_summaries=agent_summaries,
            accepted_action_count=len(accepted_actions),
            event_count=len(events),
            graph_change_explanation=graph_change_explanation,
            information_gain=information_gain,
        )
        interaction_summary = self._build_interaction_summary(interaction_sessions=interaction_sessions)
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
            "graph_change_explanation": graph_change_explanation,
            "information_gain": information_gain,
            "interaction_summary": interaction_summary,
            "key_metrics": dict(next_state.metrics),
            "agent_summaries": agent_summaries,
            "event_briefs": event_briefs,
            "narrative_summary": narrative_summary,
        }

    def _agent_display_name(self, agent) -> str | None:
        if agent is None:
            return None
        persona = getattr(agent, "persona_json", {}) or {}
        if isinstance(persona, dict):
            public_profile = persona.get("public_profile", {})
            if isinstance(public_profile, dict) and public_profile.get("entity_name"):
                return public_profile.get("entity_name")
            if persona.get("entity_name"):
                return persona.get("entity_name")
        return None

    def _agent_label(self, agent) -> str | None:
        if agent is None:
            return None
        display_name = self._agent_display_name(agent)
        role_type = getattr(agent, "role_type", None)
        if display_name and role_type:
            return f"{display_name}（{role_type}）"
        return display_name or role_type

    def _build_interaction_summary(self, *, interaction_sessions: list) -> dict:
        return {
            "session_count": len(interaction_sessions),
            "session_types": [item.session_type for item in interaction_sessions],
            "public_session_count": len([item for item in interaction_sessions if item.visibility == "public"]),
            "private_session_count": len([item for item in interaction_sessions if item.visibility == "private"]),
            "group_session_count": len([item for item in interaction_sessions if item.session_type in {"group_discussion", "public_discussion"}]),
            "session_briefs": [
                {
                    "session_id": item.session_id,
                    "session_type": item.session_type,
                    "topic": item.topic,
                    "participant_agent_ids": item.participant_agent_ids,
                    "turn_count": len(item.turns),
                    "new_information_count": int((item.outcome or {}).get("new_information_count", 0)),
                }
                for item in interaction_sessions[:6]
            ],
        }

    def _scenario_type_from_metrics(self, metrics: dict) -> str:
        return str((metrics or {}).get("scenario_type") or "case_reasoning")

    def _build_graph_change_explanation(self, *, graph_updates, accepted_actions: list, events: list[dict]) -> dict:
        new_nodes = list(getattr(graph_updates, "new_nodes", []))
        new_edges = list(getattr(graph_updates, "new_edges", []))
        updated_edges = list(getattr(graph_updates, "updated_edges", []))
        notable_actions = [
            {
                "action_type": action.action_type,
                "decision_source": action.decision_source,
                "target_entity_id": action.target_entity_id,
            }
            for action in accepted_actions[:5]
        ]
        return {
            "summary": (
                f"本轮图谱新增{len(new_nodes)}个节点、"
                f"{len(new_edges)}条新边，并更新{len(updated_edges)}条已有边。"
            ),
            "new_nodes": [
                {
                    "node_id": item.node_id,
                    "label": item.label,
                    "node_type": item.node_type,
                    "why_added": (item.attrs or {}).get("reason") or (item.attrs or {}).get("source_type"),
                }
                for item in new_nodes[:6]
            ],
            "new_edges": [
                {
                    "edge_id": item.edge_id,
                    "source": item.source,
                    "target": item.target,
                    "edge_type": item.edge_type,
                    "weight": item.weight,
                    "why_added": (item.attrs or {}).get("judge_status") or (item.attrs or {}).get("source_type"),
                }
                for item in new_edges[:8]
            ],
            "updated_edges": [
                {
                    "edge_id": item.edge_id,
                    "source": item.source,
                    "target": item.target,
                    "edge_type": item.edge_type,
                    "weight": item.weight,
                    "why_updated": (item.attrs or {}).get("judge_status") or (item.attrs or {}).get("source_type"),
                }
                for item in updated_edges[:8]
            ],
            "related_actions": notable_actions,
            "related_event_titles": [item.get("title") for item in events[:5]],
        }

    def _build_information_gain(
        self,
        *,
        graph_updates,
        accepted_actions: list,
        events: list[dict],
        next_state: WorldStateSnapshot,
        evolution_memory: dict[str, set[str]],
    ) -> dict:
        seen_node_fingerprints = evolution_memory.setdefault("node_fingerprints", set())
        seen_edge_fingerprints = evolution_memory.setdefault("edge_fingerprints", set())
        seen_action_fingerprints = evolution_memory.setdefault("action_fingerprints", set())
        seen_information_signals = evolution_memory.setdefault("information_signals", set())

        new_nodes = list(getattr(graph_updates, "new_nodes", [])) if graph_updates is not None else []
        new_edges = list(getattr(graph_updates, "new_edges", [])) if graph_updates is not None else []
        updated_edges = list(getattr(graph_updates, "updated_edges", [])) if graph_updates is not None else []
        clue_nodes = [item for item in new_nodes if getattr(item, "node_type", "") in {"clue", "evidence", "inference"}]

        node_fingerprints_by_id: dict[str, str] = {}
        novel_node_fingerprints: list[str] = []
        for node in new_nodes:
            node_fingerprint = self._node_fingerprint(node)
            if not node_fingerprint:
                continue
            node_fingerprints_by_id[getattr(node, "node_id", "")] = node_fingerprint
            if node_fingerprint not in seen_node_fingerprints:
                seen_node_fingerprints.add(node_fingerprint)
                novel_node_fingerprints.append(node_fingerprint)

        novel_edge_fingerprints: list[str] = []
        for edge in [*new_edges, *updated_edges]:
            edge_fingerprint = self._edge_fingerprint(edge, node_fingerprints_by_id=node_fingerprints_by_id)
            if not edge_fingerprint:
                continue
            if edge_fingerprint not in seen_edge_fingerprints:
                seen_edge_fingerprints.add(edge_fingerprint)
                novel_edge_fingerprints.append(edge_fingerprint)

        novel_action_fingerprints: list[str] = []
        for action in accepted_actions:
            action_fingerprint = self._action_fingerprint(action)
            if not action_fingerprint:
                continue
            if action_fingerprint not in seen_action_fingerprints:
                seen_action_fingerprints.add(action_fingerprint)
                novel_action_fingerprints.append(action_fingerprint)

        novel_information_signals: list[str] = []
        for signal in self._information_signal_fingerprints(events):
            if signal not in seen_information_signals:
                seen_information_signals.add(signal)
                novel_information_signals.append(signal)

        return {
            "new_information_count": len(novel_node_fingerprints) + len(novel_edge_fingerprints) + len(novel_action_fingerprints) + len(novel_information_signals),
            "new_entities_detected": len(novel_node_fingerprints),
            "new_relations_detected": len(novel_edge_fingerprints),
            "new_clues_detected": len(clue_nodes),
            "novel_action_patterns": len(novel_action_fingerprints),
            "novel_information_signals": len(novel_information_signals),
            "raw_counts": {
                "new_nodes": len(new_nodes),
                "new_edges": len(new_edges),
                "updated_edges": len(updated_edges),
                "events": len(events),
            },
            "state_changes": {
                "active_variables": next_state.active_variables[-4:],
                "metrics": dict(next_state.metrics),
            },
            "agent_belief_changes": [
                {
                    "agent_id": item.get("agent_id"),
                    "beliefs": (item.get("belief_updates") or {}).get("beliefs", []),
                }
                for item in next_state.agent_cognition_logs[:8]
            ],
            "current_metrics": dict(next_state.metrics),
            "accepted_action_count": len(accepted_actions),
        }

    def _initialize_evolution_memory(self, graph_snapshot: dict) -> dict[str, set[str]]:
        node_fingerprints: set[str] = set()
        node_fingerprints_by_id: dict[str, str] = {}
        for node in (graph_snapshot or {}).get("nodes", []):
            node_id = str(self._item_get(node, "id") or "")
            fingerprint = self._node_fingerprint(node)
            if not fingerprint:
                continue
            node_fingerprints.add(fingerprint)
            if node_id:
                node_fingerprints_by_id[node_id] = fingerprint

        edge_fingerprints: set[str] = set()
        for edge in (graph_snapshot or {}).get("edges", []):
            fingerprint = self._edge_fingerprint(
                edge,
                node_fingerprints_by_id=node_fingerprints_by_id,
            )
            if fingerprint:
                edge_fingerprints.add(fingerprint)

        return {
            "node_fingerprints": node_fingerprints,
            "edge_fingerprints": edge_fingerprints,
            "action_fingerprints": set(),
            "information_signals": set(),
        }

    def _normalize_text(self, value: str | None) -> str:
        return _cached_normalize_text(value)

    def _item_get(self, item, key: str, default=None):
        if isinstance(item, dict):
            return item.get(key, default)
        return getattr(item, key, default)

    def _node_fingerprint(self, node) -> str:
        node_type = self._normalize_text(
            self._item_get(node, "node_type") or self._item_get(node, "type") or ""
        )
        label = self._normalize_text(self._item_get(node, "label", ""))
        attrs = dict(self._item_get(node, "attrs", {}) or {})
        reason = self._normalize_text(attrs.get("reason"))
        entity_code = self._normalize_text(attrs.get("entity_code"))
        key = label or reason or entity_code
        if not key:
            return ""
        return f"{node_type}|{key}"

    def _edge_fingerprint(self, edge, *, node_fingerprints_by_id: dict[str, str]) -> str:
        attrs = dict(self._item_get(edge, "attrs", {}) or {})
        source_id = str(self._item_get(edge, "source", "") or "")
        target_id = str(self._item_get(edge, "target", "") or "")
        source = node_fingerprints_by_id.get(source_id) or self._normalize_text(source_id)
        target = node_fingerprints_by_id.get(target_id) or self._normalize_text(target_id)
        edge_type = self._normalize_text(self._item_get(edge, "edge_type") or self._item_get(edge, "type") or "")
        based_on_action = self._normalize_text(attrs.get("based_on_action"))
        if not source or not target or not edge_type:
            return ""
        return f"{source}->{target}:{edge_type}:{based_on_action}"

    def _action_fingerprint(self, action) -> str:
        actor = self._normalize_text(self._item_get(action, "actor_entity_id", ""))
        action_type = self._normalize_text(self._item_get(action, "action_type", ""))
        target = self._normalize_text(self._item_get(action, "target_entity_id", "") or "self")
        if not actor or not action_type:
            return ""
        return f"{actor}:{action_type}:{target}"

    def _information_signal_fingerprints(self, events: list[dict]) -> list[str]:
        """Convert text into a content-word fingerprint for fuzzy deduplication."""
        fingerprints: list[str] = []
        for item in events:
            payload = item.get("payload_json") or {}
            info_items = payload.get("information_share") or []
            for info in info_items:
                info_fp = self._normalize_text(str(info))
                if info_fp:
                    trigram_fp = self._text_to_trigram_fingerprint(info_fp)
                    fingerprints.append(f"info:{trigram_fp}")
            utterance_fp = self._normalize_text(payload.get("utterance"))
            if utterance_fp:
                trigram_fp = self._text_to_trigram_fingerprint(utterance_fp)
                fingerprints.append(f"utterance:{trigram_fp}")
        return fingerprints

    def _text_to_trigram_fingerprint(self, text: str) -> str:
        """Convert text into a fuzzy dedup fingerprint.

        Uses sorted unique content words (len>=2) rather than trigrams
        to resist rephrasing-based gaming. Two sentences that convey the
        same core meaning using different word order will produce
        overlapping word sets and thus similar fingerprints.
        """
        import re as _re
        words = _re.findall(r"[\\w\u4e00-\u9fff]{2,}", text.lower())
        if len(words) <= 4:
            return " ".join(sorted(set(words)))
        content_words = [w for w in words if w not in {"the", "a", "an", "is", "are", "was", "were", "be", "been", "of", "in", "to", "for", "on", "with", "at", "by", "from", "and", "or", "but", "not", "that", "this", "it", "has", "have", "had", "do", "does", "did", "will", "would", "could", "should", "can", "may", "might"}]
        if not content_words:
            content_words = words
        word_set = sorted(set(content_words))[:25]
        return " ".join(word_set)

    def _should_run_graph_judge(self, *, accepted_actions: list, events: list[dict]) -> bool:
        if not accepted_actions or not events:
            return False
        graph_material_actions = {
            "collect", "verify", "question", "cross_examine", "surveil",
            "speak", "clarify", "respond", "corroborate",
            "hide", "deny", "withhold", "deflect", "mislead", "counter_claim",
            "contact", "coordinate",
            "amplify", "spread",
            "announce", "comment", "broadcast", "repost",
            "adjust", "press_conference", "substitute", "hype", "interview", "headline",
            "chant", "react", "travel_story",
            "revise", "rebut", "score", "question_merit", "suggest_cite",
            "synthesize", "ruling", "escalate",
            "march", "parley", "fortify", "stratagem", "briefing", "dissuade",
            "alliance", "truce", "intelligence",
        }
        if any(action.action_type in graph_material_actions for action in accepted_actions):
            return True
        if any(event.get("related_entity_ids") for event in events):
            return True
        return False
