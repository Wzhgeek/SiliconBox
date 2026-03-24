import uuid
from collections import defaultdict
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.repositories.agent import list_agents
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.project import get_project
from app.repositories.branch import get_branch
from app.repositories.simulation import create_simulation_run
from app.repositories.simulation import create_world_states
from app.repositories.simulation import create_simulation_timeline_events
from app.repositories.simulation import get_simulation_run
from app.repositories.simulation import list_run_timeline_events
from app.repositories.simulation import list_world_states
from app.simulation.orchestrator import SimulationOrchestrator
from app.simulation.schemas import SimulationRunConfig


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
        parent_run_id: uuid.UUID | None = None,
        based_on_branch_id: uuid.UUID | None = None,
        intervention_context: dict | None = None,
        autocommit: bool = True,
        event_callback: Callable[[dict], None] | None = None,
    ) -> dict:
        if provider and provider != "rule":
            raise NotImplementedError("simulation provider is not implemented yet")

        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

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

        run = create_simulation_run(
            self.db,
            project_id=project.id,
            run_name=run_name or "主世界线_v1",
            scenario_type=project.scenario_type,
            max_rounds=max_rounds,
            config_json={
                "provider": "rule",
                "intervention_context": intervention_context or {},
                "parent_run_id": str(parent_run_id) if parent_run_id else None,
                "based_on_branch_id": str(based_on_branch_id) if based_on_branch_id else None,
            },
            summary_json={},
            current_round=max_rounds,
            stop_reason="completed",
            parent_run_id=parent_run_id,
            based_on_branch_id=based_on_branch_id,
            commit=False,
        )
        config = SimulationRunConfig(
            scenario_type=project.scenario_type,
            max_rounds=max_rounds,
            run_name=run.run_name,
            branching_enabled=True,
            branch_threshold=0.7,
            save_every_round=True,
            based_on_branch_id=str(based_on_branch_id) if based_on_branch_id else None,
            intervention_context=intervention_context or {},
        )
        orchestrator = SimulationOrchestrator()
        states, events, branches, summary = orchestrator.run(
            project_id=project.id,
            run_id=run.id,
            config=config,
            agents=agents,
            entities=entities,
            relationships=relationships,
            event_callback=event_callback,
        )

        if branch_source:
            for state in states:
                state.branch_id = branch_source.id

        create_simulation_timeline_events(self.db, events, commit=False)
        create_world_states(self.db, states, commit=False)
        self.db.add_all(branches)
        run.summary_json = summary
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
        }

    def get_run_detail(self, project_id: uuid.UUID, run_id: uuid.UUID) -> dict:
        run = get_simulation_run(self.db, run_id)
        if not run:
            raise ValueError("simulation run not found")
        if run.project_id != project_id:
            raise ValueError("simulation run not found")
        return {
            "run": run,
            "states": list_world_states(self.db, run_id),
            "events": list_run_timeline_events(self.db, run_id),
        }

    def get_rounds(self, project_id: uuid.UUID, run_id: uuid.UUID) -> dict:
        detail = self.get_run_detail(project_id, run_id)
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
        return {"run": detail["run"], "rounds": rounds}

    def get_round_detail(self, project_id: uuid.UUID, run_id: uuid.UUID, round_no: int) -> dict:
        rounds = self.get_rounds(project_id, run_id)
        round_item = next((item for item in rounds["rounds"] if item["round_no"] == round_no), None)
        if round_item is None:
            raise ValueError("simulation round not found")
        return {"run": rounds["run"], "round": round_item}
