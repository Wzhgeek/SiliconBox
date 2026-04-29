import uuid
from collections import defaultdict
from collections import OrderedDict
from collections.abc import Callable
from datetime import datetime
from datetime import timezone
from time import perf_counter

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.scenario import SimulationRunMetric
from app.repositories.agent import list_agents
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.project import create_job
from app.repositories.project import get_project
from app.repositories.project import update_job_status
from app.repositories.branch import get_branch
from app.repositories.simulation import create_simulation_run
from app.repositories.simulation import create_world_states
from app.repositories.simulation import create_simulation_timeline_events
from app.repositories.simulation import get_simulation_run
from app.repositories.simulation import list_simulation_runs
from app.repositories.simulation import update_simulation_run
from app.repositories.simulation import delete_simulation_run
from app.repositories.simulation import list_run_timeline_events
from app.repositories.simulation import list_world_states
from app.services.cancellation import register_operation
from app.services.cancellation import unregister_operation
from app.simulation.orchestrator import SimulationOrchestrator
from app.simulation.scenario_templates import get_scenario_template
from app.simulation.schemas import SimulationRunConfig
from app.simulation.snapshot_utils import compute_snapshot_delta
from app.simulation.snapshot_utils import ensure_snapshots_reconstructed
from app.simulation.snapshot_utils import reconstruct_snapshot
from app.services.scenario_registry_service import ScenarioRegistryService


_RUN_DETAIL_CACHE: OrderedDict[tuple[str, str, str], dict] = OrderedDict()
_ROUNDS_CACHE: OrderedDict[tuple[str, str, str], dict] = OrderedDict()
_ROUND_DETAIL_CACHE: OrderedDict[tuple[str, str, int, str], dict] = OrderedDict()
_CACHE_LIMIT = 64


class SimulationService:
    def __init__(self, db: Session):
        self.db = db

    def run(
        self,
        *,
        project_id: uuid.UUID,
        run_name: str | None,
        max_rounds: int,
        provider: str | None,
        mode: str | None = None,
        parent_run_id: uuid.UUID | None = None,
        based_on_branch_id: uuid.UUID | None = None,
        intervention_context: dict | None = None,
        autocommit: bool = True,
        event_callback: Callable[[dict], None] | None = None,
        is_cancelled_cb: Callable[[], bool] | None = None,
    ) -> dict:
        provider_mode = provider or "llm"
        llm_mode = (mode or "balanced").strip() or "balanced"
        if provider_mode not in {"rule", "llm"}:
            raise NotImplementedError("simulation provider is not implemented yet")

        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        scenario_service = ScenarioRegistryService(self.db)
        scenario = scenario_service.get_by_type(project.scenario_type)
        if not scenario:
            raise ValueError("scenario definition not found")
        if not scenario.enabled:
            raise ValueError("scenario definition is disabled")
        validation = scenario_service.validate(scenario.id, record_error=False)
        if not validation["valid"]:
            raise ValueError("scenario definition is invalid; fix scenario subresources before simulation")

        agents = list_agents(self.db, project_id)
        if not agents:
            raise ValueError("no agents available; run agents/init first")
        entities = list_entities(self.db, project_id)
        relationships = list_relationships(self.db, project_id)

        branch_source = None
        if based_on_branch_id:
            branch_source = get_branch(self.db, based_on_branch_id)
            if not branch_source:
                raise ValueError("based_on_branch_id not found")

        started_at = datetime.now(timezone.utc)

        run = create_simulation_run(
            self.db,
            project_id=project.id,
            run_name=run_name or "主世界线_v1",
            scenario_type=project.scenario_type,
            scenario_id=scenario.id,
            scenario_version_no=scenario.version_no,
            max_rounds=max_rounds,
            config_json={
                "provider": provider_mode,
                "resolved_provider": provider_mode,
                "llm_mode": llm_mode,
                "scenario_id": str(scenario.id),
                "scenario_type": scenario.scenario_type,
                "scenario_version_no": scenario.version_no,
                "scenario_snapshot_summary": {
                    "display_name": scenario.display_name,
                    "description": scenario.description,
                    "published_at": scenario.published_at.isoformat() if scenario.published_at else None,
                },
                "intervention_context": intervention_context or {},
                "parent_run_id": str(parent_run_id) if parent_run_id else None,
                "based_on_branch_id": str(based_on_branch_id) if based_on_branch_id else None,
                "base_graph_summary": {
                    "entity_count": len(entities),
                    "relationship_count": len(relationships),
                },
            },
            summary_json={},
            status="running",
            current_round=0,
            stop_reason=None,
            parent_run_id=parent_run_id,
            based_on_branch_id=based_on_branch_id,
            started_at=started_at,
            finished_at=None,
            commit=False,
        )
        config = SimulationRunConfig(
            scenario_type=project.scenario_type,
            max_rounds=max_rounds,
            run_name=run.run_name,
            llm_mode=llm_mode,
            use_llm_plan=(provider_mode == "llm"),
            use_llm_reflection=(provider_mode == "llm"),
            use_llm_graph_judge=(provider_mode == "llm"),
            branching_enabled=True,
            branch_threshold=0.7,
            save_every_round=True,
            based_on_branch_id=str(based_on_branch_id) if based_on_branch_id else None,
            intervention_context=intervention_context or {},
        )
        # Create a Job record for observability
        job = create_job(
            self.db,
            project_id=project.id,
            job_type="simulation",
            status="running",
            request_json={
                "run_id": str(run.id),
                "run_name": run.run_name,
                "max_rounds": max_rounds,
                "provider": provider_mode,
                "mode": llm_mode,
            },
            started_at=started_at,
        )

        pid = str(project_id)
        register_operation(pid)
        orchestrator = SimulationOrchestrator()
        started = perf_counter()
        is_cancelled = False
        try:
            states, events, branches, summary = orchestrator.run(
                project_id=project.id,
                run_id=run.id,
                config=config,
                agents=agents,
                entities=entities,
                relationships=relationships,
                llm_mode=llm_mode,
                event_callback=event_callback,
                is_cancelled_cb=is_cancelled_cb,
            )
            is_cancelled = (summary or {}).get("stop_reason") == "user_cancelled"
        except Exception as exc:
            run.status = "failed"
            run.stop_reason = "failed"
            run.finished_at = datetime.now(timezone.utc)
            run.summary_json = {
                "error": {
                    "type": type(exc).__name__,
                    "message": str(exc),
                },
                "provider": provider_mode,
                "llm_mode": llm_mode,
            }
            job.status = "failed"
            job.error_message = f"{type(exc).__name__}: {exc}"
            job.finished_at = datetime.now(timezone.utc)
            if autocommit:
                self.db.commit()
            else:
                self.db.flush()
            raise
        finally:
            unregister_operation(pid)
        total_elapsed_ms = int((perf_counter() - started) * 1000)

        if is_cancelled:
            # Save accumulated partial data before marking as cancelled
            if branch_source:
                for state in states:
                    state.branch_id = branch_source.id
            if states:
                create_world_states(self.db, states, commit=False)
            if events:
                create_simulation_timeline_events(self.db, events, commit=False)
            if branches:
                self.db.add_all(branches)
            run.current_round = int((summary or {}).get("total_rounds", len(states)))
            run.stop_reason = "user_cancelled"
            run.summary_json = summary
            run.status = "cancelled"
            run.finished_at = datetime.now(timezone.utc)
            job.status = "cancelled"
            job.finished_at = datetime.now(timezone.utc)
            if autocommit:
                self.db.commit()
                self.db.refresh(run)
            else:
                self.db.flush()
            return {
                "run_id": run.id,
                "status": run.status,
                "current_round": run.current_round,
                "total_events": len(events),
                "provider": provider_mode,
                "mode": llm_mode,
                "elapsed_ms": total_elapsed_ms,
                "cancelled": True,
            }

        if branch_source:
            for state in states:
                state.branch_id = branch_source.id

        # --- Incremental snapshot storage ---
        if get_settings().sim_incremental_snapshot and len(states) > 1:
            base_snapshot = states[0].snapshot_json
            accumulated_deltas: list[dict] = []
            for i in range(1, len(states)):
                current_snapshot = states[i].snapshot_json
                # Reconstruct full previous snapshot from base + accumulated deltas.
                # Do NOT read states[i-1].snapshot_json directly — it was already
                # replaced with a delta in the previous iteration.
                previous_snapshot = reconstruct_snapshot(base_snapshot, accumulated_deltas)
                delta = compute_snapshot_delta(previous_snapshot, current_snapshot)
                states[i].snapshot_json = delta
                accumulated_deltas.append(delta)

        create_simulation_timeline_events(self.db, events, commit=False)
        create_world_states(self.db, states, commit=False)
        self.db.add_all(branches)
        run.current_round = int((summary or {}).get("total_rounds", len(states)))
        run.stop_reason = str((summary or {}).get("stop_reason") or "completed")
        run.summary_json = summary
        run.status = "success"
        run.finished_at = datetime.now(timezone.utc)
        job.status = "success"
        job.finished_at = datetime.now(timezone.utc)
        phase_timings = (summary or {}).get("phase_timings_ms", {})
        self.db.add(
            SimulationRunMetric(
                id=uuid.uuid4(),
                run_id=run.id,
                decision_phase_ms=int(phase_timings.get("decision", 0)),
                rule_phase_ms=int(phase_timings.get("rule", 0)),
                interaction_phase_ms=int(phase_timings.get("interaction", 0)),
                event_phase_ms=int(phase_timings.get("event", 0)),
                graph_judge_phase_ms=int(phase_timings.get("graph_judge", 0)),
                state_update_phase_ms=int(phase_timings.get("state_update", 0)),
                report_build_ms=0,
                graph_update_source_counts=(summary or {}).get("graph_update_source_counts", {}),
                fallback_counts=(summary or {}).get("fallback_counts", {}),
            )
        )
        if autocommit:
            self.db.commit()
            self.db.refresh(run)
        else:
            self.db.flush()
        return {
            "run_id": run.id,
            "status": run.status,
            "current_round": run.current_round,
            "total_events": len(events),
            "provider": provider_mode,
            "mode": llm_mode,
            "elapsed_ms": total_elapsed_ms,
        }

    def get_run_detail(self, project_id: uuid.UUID, run_id: uuid.UUID) -> dict:
        run = get_simulation_run(self.db, run_id)
        if not run:
            raise ValueError("simulation run not found")
        if run.project_id != project_id:
            raise ValueError("simulation run not found")
        cache_key = (str(project_id), str(run_id), str(getattr(run, "updated_at", getattr(run, "finished_at", run.current_round))))
        cached = _RUN_DETAIL_CACHE.get(cache_key)
        if cached is not None:
            _RUN_DETAIL_CACHE.move_to_end(cache_key)
            return cached
        states = list_world_states(self.db, run_id)
        ensure_snapshots_reconstructed(states)
        detail = {
            "run": run,
            "states": states,
            "events": list_run_timeline_events(self.db, run_id),
            "scenario": {
                "scenario_id": str(run.scenario_id) if run.scenario_id else None,
                "scenario_type": run.scenario_type,
                "scenario_version_no": run.scenario_version_no,
                "scenario_snapshot_summary": (run.config_json or {}).get("scenario_snapshot_summary", {}),
            },
        }
        self._remember(_RUN_DETAIL_CACHE, cache_key, detail)
        return detail

    def list_runs(
        self,
        project_id: uuid.UUID,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ):
        """List simulation runs with optional cursor-based pagination.

        Returns (items, has_more, next_cursor) when cursor is provided,
        or just a list of items when cursor is None (backwards compatible).
        """
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        return list_simulation_runs(self.db, project_id=project_id, cursor=cursor, limit=limit)

    def update_run(self, project_id: uuid.UUID, run_id: uuid.UUID, *, run_name: str | None = None):
        run = get_simulation_run(self.db, run_id)
        if not run or run.project_id != project_id:
            raise ValueError("simulation run not found")
        if run_name is not None:
            run.run_name = run_name
        return update_simulation_run(self.db, run)

    def delete_run(self, project_id: uuid.UUID, run_id: uuid.UUID) -> None:
        run = get_simulation_run(self.db, run_id)
        if not run or run.project_id != project_id:
            raise ValueError("simulation run not found")
        delete_simulation_run(self.db, run)

    def get_rounds(self, project_id: uuid.UUID, run_id: uuid.UUID) -> dict:
        detail = self.get_run_detail(project_id, run_id)
        run = detail["run"]
        cache_key = (str(project_id), str(run_id), str(getattr(run, "updated_at", getattr(run, "finished_at", run.current_round))))
        cached = _ROUNDS_CACHE.get(cache_key)
        if cached is not None:
            _ROUNDS_CACHE.move_to_end(cache_key)
            return cached
        states_by_round = {item.round_no: item for item in detail["states"]}
        events_by_round: dict[int, list] = defaultdict(list)
        for event in detail["events"]:
            if event.round_no is not None:
                events_by_round[event.round_no].append(event)
        round_numbers = sorted(set(states_by_round) | set(events_by_round))
        rounds = [
            {
                "round_no": round_no,
                "state": states_by_round.get(round_no),
                "events": events_by_round.get(round_no, []),
            }
            for round_no in round_numbers
        ]
        result = {"run": detail["run"], "rounds": rounds}
        self._remember(_ROUNDS_CACHE, cache_key, result)
        return result

    def get_round_detail(self, project_id: uuid.UUID, run_id: uuid.UUID, round_no: int) -> dict:
        rounds = self.get_rounds(project_id, run_id)
        run = rounds["run"]
        cache_key = (
            str(project_id),
            str(run_id),
            round_no,
            str(getattr(run, "updated_at", getattr(run, "finished_at", run.current_round))),
        )
        cached = _ROUND_DETAIL_CACHE.get(cache_key)
        if cached is not None:
            _ROUND_DETAIL_CACHE.move_to_end(cache_key)
            return cached
        round_item = next((item for item in rounds["rounds"] if item["round_no"] == round_no), None)
        if round_item is None:
            raise ValueError("simulation round not found")
        result = {"run": rounds["run"], "round": round_item}
        self._remember(_ROUND_DETAIL_CACHE, cache_key, result)
        return result

    def get_project_dashboard(self, project_id: uuid.UUID) -> dict:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        # The dashboard includes the current scenario definition snapshot.
        # Reuse the same scenario registry lookup as `run()` to avoid NameError.
        scenario = ScenarioRegistryService(self.db).get_by_type(project.scenario_type)
        counts_row = self.db.execute(
            text(
                """
                SELECT
                  (SELECT count(*) FROM documents WHERE project_id = :project_id) AS document_count,
                  (SELECT count(*) FROM jobs WHERE project_id = :project_id) AS job_count,
                  (SELECT count(*) FROM entities WHERE project_id = :project_id) AS entity_count,
                  (SELECT count(*) FROM relationships WHERE project_id = :project_id) AS relationship_count,
                  (SELECT count(*) FROM agents WHERE project_id = :project_id) AS agent_count,
                  (SELECT count(*) FROM simulation_runs WHERE project_id = :project_id) AS simulation_run_count,
                  (SELECT count(*) FROM hypothesis_branches WHERE project_id = :project_id) AS branch_count,
                  (SELECT count(*) FROM interventions WHERE project_id = :project_id) AS intervention_count,
                  (SELECT count(*) FROM reports WHERE project_id = :project_id) AS report_count
                """
            ),
            {"project_id": str(project_id)},
        ).mappings().one()
        latest_run = self.db.execute(
            text(
                """
                SELECT id, run_name, status, current_round, max_rounds, summary_json, created_at
                FROM simulation_runs
                WHERE project_id = :project_id
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"project_id": str(project_id)},
        ).mappings().first()
        latest_report = self.db.execute(
            text(
                """
                SELECT id, title, report_type, status, report_json, created_at
                FROM reports
                WHERE project_id = :project_id
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"project_id": str(project_id)},
        ).mappings().first()
        return {
            "counts": {
                key: int(value or 0)
                for key, value in dict(counts_row).items()
            },
            "graph_stats": {
                "node_count": int(counts_row["entity_count"] or 0),
                "edge_count": int(counts_row["relationship_count"] or 0),
            },
            "latest_run": dict(latest_run) if latest_run else None,
            "latest_round_summary": (
                round_summaries[-1] if (round_summaries := (
                    ((latest_run["summary_json"] or {}) if latest_run else {}).get("round_summaries", []) or []
                )) else None
            ),
            "latest_report": (
                {
                    **dict(latest_report),
                    "summary": (latest_report["report_json"] or {}).get("executive_summary", {}),
                }
                if latest_report
                else None
            ),
            "scenario_template": get_scenario_template(project.scenario_type),
            "scenario_meta": {
                "scenario_id": str(scenario.id) if scenario else None,
                "scenario_version_no": scenario.version_no if scenario else None,
                "published_at": scenario.published_at.isoformat() if scenario and scenario.published_at else None,
            },
        }

    def get_agent_detail(self, project_id: uuid.UUID, agent_id: uuid.UUID) -> dict:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        agents = list_agents(self.db, project_id)
        agent = next((item for item in agents if item.id == agent_id), None)
        if agent is None:
            raise ValueError("agent not found")
        entities = {str(item.id): item for item in list_entities(self.db, project_id)}
        runs = self.db.execute(
            text(
                """
                SELECT id, summary_json, created_at
                FROM simulation_runs
                WHERE project_id = :project_id
                ORDER BY created_at DESC
                LIMIT 5
                """
            ),
            {"project_id": str(project_id)},
        ).mappings().all()
        latest_state = {}
        trajectory = []
        if runs:
            states = list_world_states(self.db, runs[0]["id"])
            ensure_snapshots_reconstructed(states)
            latest_snapshot = states[-1].snapshot_json if states else {}
            latest_state = next(
                (item for item in latest_snapshot.get("agent_states", []) if item.get("agent_id") == str(agent_id)),
                {},
            )
            for state in states:
                snapshot = state.snapshot_json
                agent_state = next(
                    (item for item in snapshot.get("agent_states", []) if item.get("agent_id") == str(agent_id)),
                    {},
                )
                trajectory.append(
                    {
                        "round_no": state.round_no,
                        "selected_action": agent_state.get("selected_action"),
                        "last_actions": list(agent_state.get("last_actions", [])),
                        "pressure_level": agent_state.get("pressure_level"),
                        "knowledge_score": agent_state.get("knowledge_score"),
                        "visible_event_titles": list(agent_state.get("recent_event_titles", [])),
                        "belief_hints": list(agent.beliefs_json or []),
                    }
                )
        memory_view = {
            "current_beliefs": list(agent.beliefs_json or []),
            "goals": list(agent.goals_json or []),
            "knowledge_scope": list(agent.knowledge_scope_json or []),
            "recent_trajectory_count": len(trajectory),
        }
        beliefs_view = {
            "traits": list(agent.traits_json or []),
            "relations": list(agent.relations_json or []),
            "action_space": list(agent.action_space_json or []),
        }
        return {
            "agent": agent,
            "entity_name": getattr(entities.get(str(agent.entity_id)), "name", None),
            "latest_state": latest_state,
            "memory_view": memory_view,
            "beliefs_view": beliefs_view,
            "trajectory": trajectory,
        }

    def get_agent_memory(self, project_id: uuid.UUID, agent_id: uuid.UUID) -> dict:
        detail = self.get_agent_detail(project_id, agent_id)
        return {
            "agent_id": agent_id,
            "entity_name": detail["entity_name"],
            "memory_view": detail["memory_view"],
            "beliefs_view": detail["beliefs_view"],
            "latest_state": detail["latest_state"],
        }

    def get_agent_sessions(self, project_id: uuid.UUID, agent_id: uuid.UUID) -> dict:
        detail = self.get_agent_detail(project_id, agent_id)
        runs = self.db.execute(
            text(
                """
                SELECT id
                FROM simulation_runs
                WHERE project_id = :project_id
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"project_id": str(project_id)},
        ).mappings().all()
        rounds = []
        if runs:
            states = list_world_states(self.db, runs[0]["id"])
            ensure_snapshots_reconstructed(states)
            for state in states:
                for log in state.snapshot_json.get("agent_cognition_logs", []):
                    if log.get("agent_id") != str(agent_id):
                        continue
                    rounds.append(
                        {
                            "round_no": state.round_no,
                            "session_key": log.get("session_key"),
                            "observation_summary": dict(log.get("observation_summary") or {}),
                            "belief_updates": dict(log.get("belief_updates") or {}),
                            "candidate_actions": list(log.get("candidate_actions") or []),
                            "final_decision": dict(log.get("final_decision") or {}),
                            "dialogue_transcript": list(log.get("dialogue_transcript") or []),
                            "reflection_notes": list(log.get("reflection_notes") or []),
                            "llm_raw_plan": dict(log.get("llm_raw_plan") or {}),
                            "llm_raw_reflection": dict(log.get("llm_raw_reflection") or {}),
                        }
                    )
        return {
            "agent_id": agent_id,
            "entity_name": detail["entity_name"],
            "rounds": rounds,
        }

    def get_agent_interactions(self, project_id: uuid.UUID, run_id: uuid.UUID) -> dict:
        detail = self.get_run_detail(project_id, run_id)
        project_agents = {str(item.id): item for item in list_agents(self.db, project_id)}
        states = detail["states"]
        events_by_round: dict[int, list] = defaultdict(list)
        for event in detail["events"]:
            if event.round_no is not None:
                events_by_round[event.round_no].append(event)

        interaction_counts: dict[tuple[str, str, str], int] = defaultdict(int)
        influence_edges: list[dict] = []
        agent_compare: dict[str, dict] = {}
        for state in states:
            snapshot = state.snapshot_json
            agent_states = {item.get("agent_id"): item for item in snapshot.get("agent_states", [])}
            for delta in snapshot.get("relationship_deltas", []):
                source_agent_id = str(delta.get("from_agent_id") or "")
                target_entity_id = str(delta.get("to_entity_id") or "")
                target_agent_id = next(
                    (agent_id for agent_id, agent in project_agents.items() if str(agent.entity_id) == target_entity_id),
                    None,
                )
                if not source_agent_id or not target_agent_id:
                    continue
                action_type = str(delta.get("action_type") or "unknown")
                interaction_counts[(source_agent_id, target_agent_id, action_type)] += 1
                influence_edges.append(
                    {
                        "source_agent_id": source_agent_id,
                        "target_agent_id": target_agent_id,
                        "relation_type": delta.get("impact"),
                        "action_type": action_type,
                        "round_no": state.round_no,
                        "weight": interaction_counts[(source_agent_id, target_agent_id, action_type)],
                        "cause_event_codes": [event.event_code for event in events_by_round.get(state.round_no, [])[:2]],
                    }
                )
            for agent_id, state_item in agent_states.items():
                if not agent_id:
                    continue
                agent_compare.setdefault(
                    agent_id,
                    {
                        "agent_id": agent_id,
                        "role_type": getattr(project_agents.get(agent_id), "role_type", None),
                        "selected_action_history": [],
                        "pressure_trend": [],
                        "knowledge_trend": [],
                        "interaction_count": 0,
                    },
                )
                agent_compare[agent_id]["selected_action_history"].append(state_item.get("selected_action"))
                agent_compare[agent_id]["pressure_trend"].append(state_item.get("pressure_level"))
                agent_compare[agent_id]["knowledge_trend"].append(state_item.get("knowledge_score"))

        for edge in influence_edges:
            agent_compare[edge["source_agent_id"]]["interaction_count"] += 1

        interaction_matrix = [
            {
                "source_agent_id": source,
                "target_agent_id": target,
                "action_type": action_type,
                "count": count,
            }
            for (source, target, action_type), count in sorted(interaction_counts.items())
        ]
        return {
            "run_id": run_id,
            "interaction_matrix": interaction_matrix,
            "influence_edges": influence_edges,
            "agent_compare": list(agent_compare.values()),
        }

    def _remember(self, cache: OrderedDict, key: tuple, value: dict) -> None:
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > _CACHE_LIMIT:
            cache.popitem(last=False)
