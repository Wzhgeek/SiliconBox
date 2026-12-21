import logging
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.router import api_router
from app.core.auth import ApiKeyMiddleware
from app.core.config import settings
from app.core.exception_handlers import register_exception_handlers
from app.core.logging_config import configure_json_logging
from app.core.logging_config import generate_request_id
from app.core.logging_config import request_id_ctx
from app.core.security_headers import SecurityHeadersMiddleware
from app.db.neo4j import close_neo4j_driver
from app.db.neo4j import neo4j_ensure_indexes
from app.db.session import SessionLocal
from app.db.session import engine
from app.models.agent import Agent
from app.models.base import Base
from app.models.branch import HypothesisBranch
from app.models.branch import Intervention
from app.models.extraction import Entity
from app.models.extraction import Relationship
from app.models.industry import IndustryAction
from app.models.industry import IndustryAuditEvent
from app.models.industry import IndustryComparison
from app.models.industry import IndustryComparisonOption
from app.models.industry import IndustryDecision
from app.models.industry import IndustryDraft
from app.models.industry import IndustryIdempotencyKey
from app.models.industry import IndustryOutcome
from app.models.industry import IndustryReport
from app.models.industry import IndustryReview
from app.models.industry import IndustrySnapshot
from app.models.industry import IndustrySource
from app.models.industry import IndustryState
from app.models.llm import LLMModel
from app.models.llm import LLMModelCatalog
from app.models.llm import LLMProvider
from app.models.llm import LLMRoutingCandidate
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

logger = logging.getLogger(__name__)


def _run_alembic_migrations() -> None:
    """Run Alembic migrations instead of inline DDL patches.

    In **local/dev** environments the app process is allowed to execute DDL
    (create_all + upgrade head).  In **production** it only logs a warning
    and expects an operator to run ``alembic upgrade head`` separately.
    """
    alembic_dir = os.path.join(os.path.dirname(__file__), "..", "alembic")
    is_production = settings.app_env.lower() != "local"

    if settings.should_apply_schema_patches:
        if is_production:
            logger.warning(
                "app_env=%s — refusing to run Alembic migrations inside the app process. "
                "Run manually:  cd %s && alembic upgrade head",
                settings.app_env,
                alembic_dir,
            )
        else:
            import subprocess

            result = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=os.path.join(os.path.dirname(__file__), ".."),
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                logger.warning("Alembic upgrade failed (non-zero exit): %s", result.stderr)
            else:
                logger.info("Alembic upgrade completed")
    else:
        logger.info("Skip schema patches on startup because should_apply_schema_patches=false")


def run_app_startup_bootstrap() -> None:
    """建表、补丁、LLM 注册与内置场景种子；与 FastAPI startup 共用，也可由 scripts 独立调用。"""
    configure_json_logging()
    _ = (
        Project,
        Document,
        Job,
        Entity,
        Relationship,
        SimulationRun,
        WorldState,
        IndustryDraft,
        IndustrySnapshot,
        IndustrySource,
        IndustryState,
        IndustryComparison,
        IndustryComparisonOption,
        IndustryReview,
        IndustryDecision,
        IndustryAction,
        IndustryOutcome,
        IndustryReport,
        IndustryIdempotencyKey,
        IndustryAuditEvent,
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
        LLMModelCatalog,
        LLMRoutingPolicy,
        LLMRoutingCandidate,
    )
    if settings.should_bootstrap_schema:
        Base.metadata.create_all(bind=engine)
    else:
        logger.info("Skip schema bootstrap on startup because should_bootstrap_schema=false")

    _run_alembic_migrations()
    neo4j_ensure_indexes()
    db = SessionLocal()
    try:
        LLMRegistryService(db).bootstrap_from_settings()
        ScenarioRegistryService(db).bootstrap_defaults()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    run_app_startup_bootstrap()
    yield
    close_neo4j_driver()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        version="0.0.2",
        lifespan=lifespan,
    )
    # Starlette wraps the *last-added* middleware outermost.  Desired request
    # flow (outermost → innermost):
    #
    #   SecurityHeaders → request id → CORS → GZip → API-key auth → router
    #
    # - CORS must sit outside API-key auth so preflight is answered without
    #   credentials and 401/503 responses still carry CORS headers.
    # - SecurityHeaders must sit outside auth so auth-rejected responses also
    #   get nosniff/DENY/no-referrer/Permissions-Policy.
    # - The request-id middleware is registered after the three below (so it
    #   wraps them) and SecurityHeaders is added last (outermost); this keeps
    #   X-Request-ID on successful and auth-rejected responses alike.
    app.add_middleware(ApiKeyMiddleware)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_request_id(request, call_next):
        generate_request_id()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id_ctx.get() or ""
        return response

    # Outermost: must be added last.
    app.add_middleware(SecurityHeadersMiddleware)

    app.include_router(api_router, prefix="/api/v1")
    register_exception_handlers(app)

    return app


app = create_app()
