from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.router import api_router
from app.core.config import settings
from app.db.session import SessionLocal
from app.db.session import engine
from app.models.agent import Agent
from app.models.base import Base
from app.models.branch import HypothesisBranch
from app.models.branch import Intervention
from app.models.extraction import Entity
from app.models.extraction import Relationship
from app.models.llm import LLMModel
from app.models.llm import LLMProvider
from app.models.llm import LLMRoutingPolicy
from app.models.project import Document
from app.models.project import Job
from app.models.project import Project
from app.models.report import Report
from app.models.scenario import LLMCallTrace
from app.models.scenario import ScenarioConfigError
from app.models.scenario import ScenarioDefinition
from app.models.scenario import ScenarioGraphPolicy
from app.models.scenario import ScenarioInteractionTemplate
from app.models.scenario import ScenarioReportTemplate
from app.models.scenario import ScenarioRoleTemplate
from app.models.scenario import ScenarioRuleConfig
from app.models.scenario import SimulationRunMetric
from app.models.simulation import SimulationRun
from app.models.simulation import WorldState
from app.models.timeline import TimelineEvent
from app.services.llm_registry_service import LLMRegistryService
from app.services.scenario_registry_service import ScenarioRegistryService


def _apply_schema_patches() -> None:
    statements = [
        "ALTER TABLE IF EXISTS scenario_definitions ADD COLUMN IF NOT EXISTS version_no INTEGER NOT NULL DEFAULT 1",
        "ALTER TABLE IF EXISTS scenario_definitions ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ NULL",
        "ALTER TABLE IF EXISTS simulation_runs ADD COLUMN IF NOT EXISTS scenario_id UUID NULL",
        "ALTER TABLE IF EXISTS simulation_runs ADD COLUMN IF NOT EXISTS scenario_version_no INTEGER NULL",
    ]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        version="0.0.2",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router, prefix="/api/v1")

    @app.on_event("startup")
    def startup_bootstrap() -> None:
        # Importing model classes above ensures Base metadata knows every table.
        _ = (
            Project,
            Document,
            Job,
            Entity,
            Relationship,
            SimulationRun,
            WorldState,
            Agent,
            HypothesisBranch,
            Intervention,
            TimelineEvent,
            Report,
            ScenarioDefinition,
            ScenarioRoleTemplate,
            ScenarioRuleConfig,
            ScenarioInteractionTemplate,
            ScenarioGraphPolicy,
            ScenarioReportTemplate,
            ScenarioConfigError,
            LLMCallTrace,
            SimulationRunMetric,
            LLMProvider,
            LLMModel,
            LLMRoutingPolicy,
        )
        Base.metadata.create_all(bind=engine)
        _apply_schema_patches()
        db = SessionLocal()
        try:
            LLMRegistryService(db).bootstrap_from_settings()
            ScenarioRegistryService(db).bootstrap_defaults()
        finally:
            db.close()
    return app


app = create_app()
