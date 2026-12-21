import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context

# Ensure the app package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _get_database_url() -> str:
    """Read the database URL from app settings, bypassing alembic.ini."""
    from app.core.config import settings  # noqa: F811

    return settings.postgres_dsn


# Alembic Config object
config = context.config

# Override sqlalchemy.url from app settings
config.set_main_option("sqlalchemy.url", _get_database_url())

# Interpret logging config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import all models so autogenerate can inspect them
from app.models import (  # noqa: E402, F401
    Agent,
    Document,
    Entity,
    HypothesisBranch,
    Intervention,
    Job,
    LLMCallTrace,
    LLMModel,
    LLMModelCatalog,
    LLMProvider,
    LLMRoutingCandidate,
    LLMRoutingPolicy,
    Project,
    Relationship,
    Report,
    ScenarioConfigError,
    ScenarioDefinition,
    ScenarioGraphPolicy,
    ScenarioInteractionTemplate,
    ScenarioReportTemplate,
    ScenarioRoleTemplate,
    ScenarioRuleConfig,
    SimulationRun,
    SimulationRunMetric,
    TimelineEvent,
    WorldState,
)
from app.models.industry import IndustryAction  # noqa: E402, F401
from app.models.industry import IndustryAuditEvent  # noqa: E402, F401
from app.models.industry import IndustryComparison  # noqa: E402, F401
from app.models.industry import IndustryComparisonOption  # noqa: E402, F401
from app.models.industry import IndustryDecision  # noqa: E402, F401
from app.models.industry import IndustryDraft  # noqa: E402, F401
from app.models.industry import IndustryIdempotencyKey  # noqa: E402, F401
from app.models.industry import IndustryOutcome  # noqa: E402, F401
from app.models.industry import IndustryReport  # noqa: E402, F401
from app.models.industry import IndustryReview  # noqa: E402, F401
from app.models.industry import IndustrySnapshot  # noqa: E402, F401
from app.models.industry import IndustrySource  # noqa: E402, F401
from app.models.industry import IndustryState  # noqa: E402, F401
from app.models.base import Base  # noqa: E402

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
