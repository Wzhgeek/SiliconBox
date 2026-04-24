"""Schema patches — idempotent DDL from _apply_schema_patches().

All statements use IF EXISTS / IF NOT EXISTS guards so they are safe to run
on databases that already had patches applied via the old bootstrapping path.

These patches:
  - Widen scenario_type / role_type columns to VARCHAR(64)
  - Add versioning columns to scenario_definitions / simulation_runs
  - Drop legacy CHECK constraints and replace with broader ones
  - Normalize report_type values
  - Create llm_model_catalog and llm_routing_candidates tables
  - Add foreign keys with ON DELETE CASCADE on scenario subtables
  - Add unique indexes on scenario subtables
"""

import sqlalchemy as sa
from alembic import op

revision: str = "0bae68b849f3"
down_revision: str = "85eae09084f8"


def upgrade() -> None:
    # Column additions
    op.execute(
        "ALTER TABLE IF EXISTS scenario_definitions ADD COLUMN IF NOT EXISTS "
        "version_no INTEGER NOT NULL DEFAULT 1"
    )
    op.execute(
        "ALTER TABLE IF EXISTS scenario_definitions ADD COLUMN IF NOT EXISTS "
        "published_at TIMESTAMPTZ NULL"
    )

    # Widen type columns
    op.execute("ALTER TABLE IF EXISTS projects ALTER COLUMN scenario_type TYPE VARCHAR(64)")
    op.execute("ALTER TABLE IF EXISTS simulation_runs ALTER COLUMN scenario_type TYPE VARCHAR(64)")
    op.execute("ALTER TABLE IF EXISTS agents ALTER COLUMN role_type TYPE VARCHAR(64)")

    # Simulation run schema tracking
    op.execute("ALTER TABLE IF EXISTS simulation_runs ADD COLUMN IF NOT EXISTS scenario_id UUID NULL")
    op.execute(
        "ALTER TABLE IF EXISTS simulation_runs ADD COLUMN IF NOT EXISTS "
        "scenario_version_no INTEGER NULL"
    )

    # Drop old type CHECK constraints on projects
    op.execute("""
        DO $$
        DECLARE cname TEXT;
        BEGIN
          IF to_regclass('projects') IS NULL THEN RETURN; END IF;
          FOR cname IN
            SELECT conname FROM pg_constraint
            WHERE conrelid = 'projects'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%scenario_type%'
          LOOP
            EXECUTE format('ALTER TABLE projects DROP CONSTRAINT IF EXISTS %I', cname);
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
    """)

    # Drop old type CHECK constraints on agents
    op.execute("""
        DO $$
        DECLARE cname TEXT;
        BEGIN
          IF to_regclass('agents') IS NULL THEN RETURN; END IF;
          FOR cname IN
            SELECT conname FROM pg_constraint
            WHERE conrelid = 'agents'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%role_type%'
          LOOP
            EXECUTE format('ALTER TABLE agents DROP CONSTRAINT IF EXISTS %I', cname);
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
    """)

    # Drop old type CHECK constraints on simulation_runs
    op.execute("""
        DO $$
        DECLARE cname TEXT;
        BEGIN
          IF to_regclass('simulation_runs') IS NULL THEN RETURN; END IF;
          FOR cname IN
            SELECT conname FROM pg_constraint
            WHERE conrelid = 'simulation_runs'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%scenario_type%'
          LOOP
            EXECUTE format('ALTER TABLE simulation_runs DROP CONSTRAINT IF EXISTS %I', cname);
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
    """)

    # Drop old report_type constraints
    op.execute("""
        DO $$
        DECLARE cname TEXT;
        BEGIN
          IF to_regclass('reports') IS NULL THEN RETURN; END IF;
          FOR cname IN
            SELECT conname FROM pg_constraint
            WHERE conrelid = 'reports'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%report_type%'
          LOOP
            EXECUTE format('ALTER TABLE reports DROP CONSTRAINT IF EXISTS %I', cname);
          END LOOP;
        END $$;
    """)

    # Normalize report_type values
    op.execute("UPDATE reports SET report_type = 'simple' WHERE report_type = 'summary'")
    op.execute(
        "UPDATE reports SET report_type = 'detailed' WHERE report_type IN "
        "('causal', 'branch_compare', 'intervention')"
    )

    # Add new report_type constraint
    op.execute("""
        DO $$
        BEGIN
          IF to_regclass('reports') IS NULL THEN RETURN; END IF;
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
    """)

    # Unique indexes on scenario subtables
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_scenario_role_templates_scenario_role "
        "ON scenario_role_templates(scenario_id, role_type)"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_scenario_interaction_templates_scenario_code "
        "ON scenario_interaction_templates(scenario_id, template_code)"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_scenario_graph_policies_scenario_code "
        "ON scenario_graph_policies(scenario_id, policy_code)"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_scenario_report_templates_scenario_code "
        "ON scenario_report_templates(scenario_id, template_code)"
    )

    # Foreign keys on scenario subtables (CASCADE)
    _cascade_scenario_fk("scenario_role_templates")
    _cascade_scenario_fk("scenario_rule_configs")
    _cascade_scenario_fk("scenario_interaction_templates")
    _cascade_scenario_fk("scenario_graph_policies")
    _cascade_scenario_fk("scenario_report_templates")

    # scenario_config_errors FK (SET NULL, not CASCADE)
    op.execute(
        "ALTER TABLE IF EXISTS scenario_config_errors "
        "DROP CONSTRAINT IF EXISTS scenario_config_errors_scenario_id_fkey"
    )
    op.execute(
        "ALTER TABLE IF EXISTS scenario_config_errors "
        "ADD CONSTRAINT scenario_config_errors_scenario_id_fkey "
        "FOREIGN KEY (scenario_id) REFERENCES scenario_definitions(id) ON DELETE SET NULL"
    )

    # LLM provider extra columns
    for col, dtype, default in [
        ("transport_kind", "VARCHAR(64)", "'openai_compatible'"),
        ("endpoint_type", "VARCHAR(64)", "'chat_completions'"),
        ("health_status", "VARCHAR(32)", "'unknown'"),
    ]:
        op.execute(
            f"ALTER TABLE IF EXISTS llm_providers ADD COLUMN IF NOT EXISTS "
            f"{col} {dtype} NOT NULL DEFAULT {default}"
        )

    for col, dtype in [
        ("upstream_model_id", "VARCHAR(128)"),
        ("tags_json", "JSONB"),
        ("base_url", "TEXT"),
        ("api_key", "TEXT"),
    ]:
        nullable_default = " NOT NULL DEFAULT '[]'::jsonb" if col == "tags_json" else ""
        op.execute(
            f"ALTER TABLE IF EXISTS llm_models ADD COLUMN IF NOT EXISTS "
            f"{col} {dtype}{nullable_default}"
        )

    # New tables
    op.execute("""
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
    """)
    op.execute("""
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
    """)

    # Indexes on new tables
    for idx_name, table, col in [
        ("idx_llm_model_catalog_provider_id", "llm_model_catalog", "provider_id"),
        ("idx_llm_routing_candidates_policy_id", "llm_routing_candidates", "policy_id"),
        ("idx_llm_routing_candidates_provider_id", "llm_routing_candidates", "provider_id"),
        ("idx_llm_routing_candidates_model_id", "llm_routing_candidates", "model_id"),
    ]:
        op.execute(f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table}({col})")


def downgrade() -> None:
    """Revert schema patches.

    Drops only the columns/tables/constraints that were added by upgrade().
    Does NOT attempt to recreate the old CHECK constraints (they were already
    dropped and their exact form may not be recoverable).
    """
    op.drop_index("idx_llm_routing_candidates_model_id", table_name="llm_routing_candidates", if_exists=True)
    op.drop_index("idx_llm_routing_candidates_provider_id", table_name="llm_routing_candidates", if_exists=True)
    op.drop_index("idx_llm_routing_candidates_policy_id", table_name="llm_routing_candidates", if_exists=True)
    op.drop_index("idx_llm_model_catalog_provider_id", table_name="llm_model_catalog", if_exists=True)

    op.execute("DROP TABLE IF EXISTS llm_routing_candidates CASCADE")
    op.execute("DROP TABLE IF EXISTS llm_model_catalog CASCADE")

    for col in ["api_key", "base_url", "tags_json", "upstream_model_id"]:
        op.execute(f"ALTER TABLE IF EXISTS llm_models DROP COLUMN IF EXISTS {col}")
    for col in ["health_status", "endpoint_type", "transport_kind"]:
        op.execute(f"ALTER TABLE IF EXISTS llm_providers DROP COLUMN IF EXISTS {col}")

    op.execute(
        "ALTER TABLE IF EXISTS scenario_config_errors "
        "DROP CONSTRAINT IF EXISTS scenario_config_errors_scenario_id_fkey"
    )

    for table in [
        "scenario_report_templates", "scenario_graph_policies",
        "scenario_interaction_templates", "scenario_rule_configs",
        "scenario_role_templates",
    ]:
        op.execute(f"ALTER TABLE IF EXISTS {table} DROP CONSTRAINT IF EXISTS {table}_scenario_id_fkey")

    for idx_name in [
        "uq_scenario_report_templates_scenario_code",
        "uq_scenario_graph_policies_scenario_code",
        "uq_scenario_interaction_templates_scenario_code",
        "uq_scenario_role_templates_scenario_role",
    ]:
        op.drop_index(idx_name, if_exists=True)

    op.execute("ALTER TABLE IF EXISTS simulation_runs DROP COLUMN IF EXISTS scenario_version_no")
    op.execute("ALTER TABLE IF EXISTS simulation_runs DROP COLUMN IF EXISTS scenario_id")
    op.execute("ALTER TABLE IF EXISTS scenario_definitions DROP COLUMN IF EXISTS published_at")
    op.execute("ALTER TABLE IF EXISTS scenario_definitions DROP COLUMN IF EXISTS version_no")


def _cascade_scenario_fk(table: str) -> None:
    """Helper: replace a scenario FK with ON DELETE CASCADE."""
    constraint_name = f"{table}_scenario_id_fkey"
    op.execute(
        f"ALTER TABLE IF EXISTS {table} DROP CONSTRAINT IF EXISTS {constraint_name}"
    )
    op.execute(
        f"ALTER TABLE IF EXISTS {table} ADD CONSTRAINT {constraint_name} "
        f"FOREIGN KEY (scenario_id) REFERENCES scenario_definitions(id) ON DELETE CASCADE"
    )
