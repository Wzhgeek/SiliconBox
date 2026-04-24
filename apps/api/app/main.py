import logging
from contextlib import asynccontextmanager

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


def _apply_schema_patches() -> None:
    statements = [
        "ALTER TABLE IF EXISTS scenario_definitions ADD COLUMN IF NOT EXISTS version_no INTEGER NOT NULL DEFAULT 1",
        "ALTER TABLE IF EXISTS scenario_definitions ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ NULL",
        "ALTER TABLE IF EXISTS projects ALTER COLUMN scenario_type TYPE VARCHAR(64)",
        "ALTER TABLE IF EXISTS simulation_runs ALTER COLUMN scenario_type TYPE VARCHAR(64)",
        "ALTER TABLE IF EXISTS agents ALTER COLUMN role_type TYPE VARCHAR(64)",
        "ALTER TABLE IF EXISTS simulation_runs ADD COLUMN IF NOT EXISTS scenario_id UUID NULL",
        "ALTER TABLE IF EXISTS simulation_runs ADD COLUMN IF NOT EXISTS scenario_version_no INTEGER NULL",
        """
        DO $$
        DECLARE
          constraint_name TEXT;
        BEGIN
          IF to_regclass('projects') IS NULL THEN
            RETURN;
          END IF;
          FOR constraint_name IN
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'projects'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%scenario_type%'
          LOOP
            EXECUTE format('ALTER TABLE projects DROP CONSTRAINT IF EXISTS %I', constraint_name);
          END LOOP;
          IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'projects'::regclass
              AND conname = 'projects_scenario_type_check'
          ) THEN
            ALTER TABLE projects
            ADD CONSTRAINT projects_scenario_type_check
            CHECK (scenario_type ~ '^[a-z][a-z0-9_]{1,63}$');
          END IF;
        END $$;
        """,
        """
        DO $$
        DECLARE
          constraint_name TEXT;
        BEGIN
          IF to_regclass('agents') IS NULL THEN
            RETURN;
          END IF;
          FOR constraint_name IN
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'agents'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%role_type%'
          LOOP
            EXECUTE format('ALTER TABLE agents DROP CONSTRAINT IF EXISTS %I', constraint_name);
          END LOOP;
          IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'agents'::regclass
              AND conname = 'agents_role_type_check'
          ) THEN
            ALTER TABLE agents
            ADD CONSTRAINT agents_role_type_check
            CHECK (char_length(btrim(role_type)) > 0);
          END IF;
        END $$;
        """,
        """
        DO $$
        DECLARE
          constraint_name TEXT;
        BEGIN
          IF to_regclass('simulation_runs') IS NULL THEN
            RETURN;
          END IF;
          FOR constraint_name IN
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'simulation_runs'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%scenario_type%'
          LOOP
            EXECUTE format('ALTER TABLE simulation_runs DROP CONSTRAINT IF EXISTS %I', constraint_name);
          END LOOP;
          IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'simulation_runs'::regclass
              AND conname = 'simulation_runs_scenario_type_check'
          ) THEN
            ALTER TABLE simulation_runs
            ADD CONSTRAINT simulation_runs_scenario_type_check
            CHECK (scenario_type ~ '^[a-z][a-z0-9_]{1,63}$');
          END IF;
        END $$;
        """,
        """
        DO $$
        DECLARE
          constraint_name TEXT;
        BEGIN
          IF to_regclass('reports') IS NULL THEN
            RETURN;
          END IF;
          FOR constraint_name IN
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'reports'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%report_type%'
          LOOP
            EXECUTE format('ALTER TABLE reports DROP CONSTRAINT IF EXISTS %I', constraint_name);
          END LOOP;
        END $$;
        """,
        "UPDATE reports SET report_type = 'simple' WHERE report_type = 'summary'",
        "UPDATE reports SET report_type = 'detailed' WHERE report_type IN ('causal', 'branch_compare', 'intervention')",
        """
        DO $$
        BEGIN
          IF to_regclass('reports') IS NULL THEN
            RETURN;
          END IF;
          IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'reports'::regclass
              AND conname = 'reports_report_type_check'
          ) THEN
            ALTER TABLE reports
            ADD CONSTRAINT reports_report_type_check
            CHECK (report_type IN ('simple', 'detailed'));
          END IF;
        END $$;
        """,
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_scenario_role_templates_scenario_role ON scenario_role_templates(scenario_id, role_type)",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_scenario_interaction_templates_scenario_code ON scenario_interaction_templates(scenario_id, template_code)",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_scenario_graph_policies_scenario_code ON scenario_graph_policies(scenario_id, policy_code)",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_scenario_report_templates_scenario_code ON scenario_report_templates(scenario_id, template_code)",
        "ALTER TABLE IF EXISTS scenario_role_templates DROP CONSTRAINT IF EXISTS scenario_role_templates_scenario_id_fkey",
        "ALTER TABLE IF EXISTS scenario_role_templates ADD CONSTRAINT scenario_role_templates_scenario_id_fkey FOREIGN KEY (scenario_id) REFERENCES scenario_definitions(id) ON DELETE CASCADE",
        "ALTER TABLE IF EXISTS scenario_rule_configs DROP CONSTRAINT IF EXISTS scenario_rule_configs_scenario_id_fkey",
        "ALTER TABLE IF EXISTS scenario_rule_configs ADD CONSTRAINT scenario_rule_configs_scenario_id_fkey FOREIGN KEY (scenario_id) REFERENCES scenario_definitions(id) ON DELETE CASCADE",
        "ALTER TABLE IF EXISTS scenario_interaction_templates DROP CONSTRAINT IF EXISTS scenario_interaction_templates_scenario_id_fkey",
        "ALTER TABLE IF EXISTS scenario_interaction_templates ADD CONSTRAINT scenario_interaction_templates_scenario_id_fkey FOREIGN KEY (scenario_id) REFERENCES scenario_definitions(id) ON DELETE CASCADE",
        "ALTER TABLE IF EXISTS scenario_graph_policies DROP CONSTRAINT IF EXISTS scenario_graph_policies_scenario_id_fkey",
        "ALTER TABLE IF EXISTS scenario_graph_policies ADD CONSTRAINT scenario_graph_policies_scenario_id_fkey FOREIGN KEY (scenario_id) REFERENCES scenario_definitions(id) ON DELETE CASCADE",
        "ALTER TABLE IF EXISTS scenario_report_templates DROP CONSTRAINT IF EXISTS scenario_report_templates_scenario_id_fkey",
        "ALTER TABLE IF EXISTS scenario_report_templates ADD CONSTRAINT scenario_report_templates_scenario_id_fkey FOREIGN KEY (scenario_id) REFERENCES scenario_definitions(id) ON DELETE CASCADE",
        "ALTER TABLE IF EXISTS scenario_config_errors DROP CONSTRAINT IF EXISTS scenario_config_errors_scenario_id_fkey",
        "ALTER TABLE IF EXISTS scenario_config_errors ADD CONSTRAINT scenario_config_errors_scenario_id_fkey FOREIGN KEY (scenario_id) REFERENCES scenario_definitions(id) ON DELETE SET NULL",
        "ALTER TABLE IF EXISTS llm_providers ADD COLUMN IF NOT EXISTS transport_kind VARCHAR(64) NOT NULL DEFAULT 'openai_compatible'",
        "ALTER TABLE IF EXISTS llm_providers ADD COLUMN IF NOT EXISTS endpoint_type VARCHAR(64) NOT NULL DEFAULT 'chat_completions'",
        "ALTER TABLE IF EXISTS llm_providers ADD COLUMN IF NOT EXISTS health_status VARCHAR(32) NOT NULL DEFAULT 'unknown'",
        "ALTER TABLE IF EXISTS llm_models ADD COLUMN IF NOT EXISTS upstream_model_id VARCHAR(128)",
        "ALTER TABLE IF EXISTS llm_models ADD COLUMN IF NOT EXISTS tags_json JSONB NOT NULL DEFAULT '[]'::jsonb",
        "ALTER TABLE IF EXISTS llm_models ADD COLUMN IF NOT EXISTS base_url TEXT",
        "ALTER TABLE IF EXISTS llm_models ADD COLUMN IF NOT EXISTS api_key TEXT",
        """
        CREATE TABLE IF NOT EXISTS llm_model_catalog (
          id UUID PRIMARY KEY,
          provider_id UUID NOT NULL REFERENCES llm_providers(id) ON DELETE CASCADE,
          model_code VARCHAR(128) NOT NULL,
          display_name VARCHAR(255) NOT NULL,
          model_family VARCHAR(64),
          context_window INTEGER,
          enabled BOOLEAN NOT NULL DEFAULT TRUE,
          capabilities_json JSONB NOT NULL DEFAULT '{}'::jsonb,
          pricing_json JSONB NOT NULL DEFAULT '{}'::jsonb,
          source_meta_json JSONB NOT NULL DEFAULT '{}'::jsonb,
          created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          CONSTRAINT uq_llm_model_catalog_provider_model_code UNIQUE(provider_id, model_code)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS llm_routing_candidates (
          id UUID PRIMARY KEY,
          policy_id UUID NOT NULL REFERENCES llm_routing_policies(id) ON DELETE CASCADE,
          order_no INTEGER NOT NULL DEFAULT 1,
          provider_id UUID REFERENCES llm_providers(id) ON DELETE SET NULL,
          model_id UUID REFERENCES llm_models(id) ON DELETE SET NULL,
          enabled BOOLEAN NOT NULL DEFAULT TRUE,
          config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
          created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          CONSTRAINT uq_llm_routing_candidates_policy_order UNIQUE(policy_id, order_no)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_llm_model_catalog_provider_id ON llm_model_catalog(provider_id)",
        "CREATE INDEX IF NOT EXISTS idx_llm_routing_candidates_policy_id ON llm_routing_candidates(policy_id)",
        "CREATE INDEX IF NOT EXISTS idx_llm_routing_candidates_provider_id ON llm_routing_candidates(provider_id)",
        "CREATE INDEX IF NOT EXISTS idx_llm_routing_candidates_model_id ON llm_routing_candidates(model_id)",
    ]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def run_app_startup_bootstrap() -> None:
    """建表、补丁、LLM 注册与内置场景种子；与 FastAPI startup 共用，也可由 scripts 独立调用。"""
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
        LLMModelCatalog,
        LLMRoutingPolicy,
        LLMRoutingCandidate,
    )
    if settings.should_bootstrap_schema:
        Base.metadata.create_all(bind=engine)
    else:
        logger.info("Skip schema bootstrap on startup because should_bootstrap_schema=false")

    if settings.should_apply_schema_patches:
        _apply_schema_patches()
    else:
        logger.info("Skip schema patches on startup because should_apply_schema_patches=false")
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


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        version="0.0.2",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router, prefix="/api/v1")

    return app


app = create_app()
