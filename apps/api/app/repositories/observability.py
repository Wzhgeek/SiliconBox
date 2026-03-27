import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.scenario import LLMCallTrace
from app.models.scenario import ScenarioConfigError
from app.models.scenario import SimulationRunMetric


def create_llm_call_trace(db: Session, item: LLMCallTrace) -> LLMCallTrace:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def list_llm_call_traces(db: Session, *, limit: int = 100) -> list[LLMCallTrace]:
    stmt = select(LLMCallTrace).order_by(LLMCallTrace.created_at.desc()).limit(limit)
    return list(db.scalars(stmt).all())


def get_llm_call_trace(db: Session, trace_id: uuid.UUID) -> LLMCallTrace | None:
    return db.get(LLMCallTrace, trace_id)


def create_simulation_run_metric(db: Session, item: SimulationRunMetric) -> SimulationRunMetric:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def get_simulation_run_metric(db: Session, run_id: uuid.UUID) -> SimulationRunMetric | None:
    stmt = select(SimulationRunMetric).where(SimulationRunMetric.run_id == run_id).order_by(SimulationRunMetric.created_at.desc())
    return db.scalar(stmt)


def create_scenario_config_error(db: Session, item: ScenarioConfigError) -> ScenarioConfigError:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def list_scenario_config_errors(db: Session, *, limit: int = 100) -> list[ScenarioConfigError]:
    stmt = select(ScenarioConfigError).order_by(ScenarioConfigError.created_at.desc()).limit(limit)
    return list(db.scalars(stmt).all())
