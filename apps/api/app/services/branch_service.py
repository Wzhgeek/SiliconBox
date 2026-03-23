import uuid

from sqlalchemy.orm import Session

from sqlalchemy.exc import SQLAlchemyError

from app.repositories.branch import create_branch
from app.repositories.branch import create_intervention
from app.repositories.branch import get_branch
from app.repositories.branch import get_intervention
from app.repositories.branch import list_interventions
from app.repositories.branch import list_branches
from app.repositories.branch import mark_intervention_applied
from app.repositories.project import get_project
from app.repositories.simulation import find_rerun_by_branch_id
from app.repositories.simulation import get_simulation_run
from app.repositories.simulation import list_world_states
from app.services.simulation_service import SimulationService


class BranchService:
    def __init__(self, db: Session):
        self.db = db

    def create_intervention(self, *, project_id: uuid.UUID, payload) -> dict:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        run = get_simulation_run(self.db, payload.run_id)
        if not run or run.project_id != project_id:
            raise ValueError("simulation run not found")

        item = create_intervention(
            self.db,
            project_id=project_id,
            run_id=payload.run_id,
            branch_id=None,
            target_round_no=payload.target_round_no,
            intervention_type=payload.intervention_type,
            title=payload.title,
            raw_input=payload.raw_input,
            normalized_json={"title": payload.title, "raw_input": payload.raw_input},
            impact_scope_json={"target_round_no": payload.target_round_no},
        )
        return {"intervention_id": item.id, "status": item.status}

    def apply_intervention(self, *, project_id: uuid.UUID, intervention_id: uuid.UUID, payload) -> dict:
        intervention = get_intervention(self.db, intervention_id)
        if not intervention or intervention.project_id != project_id:
            raise ValueError("intervention not found")
        if intervention.status == "applied" and intervention.branch_id:
            existing_branch = get_branch(self.db, intervention.branch_id)
            existing_run = find_rerun_by_branch_id(self.db, intervention.branch_id)
            if existing_branch and existing_run:
                return {"branch_id": existing_branch.id, "run_id": existing_run.id, "status": "applied"}
        if not intervention.run_id:
            raise ValueError("intervention has no source run")
        source_run = get_simulation_run(self.db, intervention.run_id)
        if not source_run:
            raise ValueError("source simulation run not found")

        states = list_world_states(self.db, source_run.id)
        source_state = None
        if intervention.target_round_no is not None:
            for item in states:
                if item.round_no == intervention.target_round_no:
                    source_state = item
                    break
        if source_state is None and states:
            source_state = states[-1]
        try:
            branch = create_branch(
                self.db,
                project_id=project_id,
                run_id=source_run.id,
                source_state_id=source_state.id if source_state else None,
                branch_name=payload.new_run_name or f"{intervention.title}_branch",
                trigger_type="intervention",
                trigger_round_no=intervention.target_round_no or source_run.current_round,
                trigger_reason=intervention.raw_input,
                probability_score=0.55,
                risk_score=0.65,
                branch_summary={"intervention_title": intervention.title},
                commit=False,
            )
            mark_intervention_applied(self.db, intervention, branch.id)

            simulation_service = SimulationService(self.db)
            rerun = simulation_service.run(
                project_id=project_id,
                run_name=payload.new_run_name or f"{intervention.title}_rerun",
                max_rounds=payload.max_rounds or 3,
                provider="rule",
                parent_run_id=source_run.id,
                based_on_branch_id=branch.id,
                intervention_context={
                    "intervention_id": str(intervention.id),
                    "title": intervention.title,
                    "type": intervention.intervention_type,
                    "target_round_no": intervention.target_round_no,
                },
                autocommit=False,
            )
            self.db.commit()
            self.db.refresh(branch)
            self.db.refresh(intervention)
            return {"branch_id": branch.id, "run_id": rerun["run_id"], "status": "applied"}
        except SQLAlchemyError as exc:
            self.db.rollback()
            raise ValueError(f"apply intervention failed: {exc.__class__.__name__}") from exc

    def list_branches(self, *, project_id: uuid.UUID, run_id: uuid.UUID | None) -> list:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        return list_branches(self.db, project_id, run_id)

    def list_interventions(self, *, project_id: uuid.UUID) -> list:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        return list_interventions(self.db, project_id)
