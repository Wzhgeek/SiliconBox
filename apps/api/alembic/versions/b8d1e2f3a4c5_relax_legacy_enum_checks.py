"""Relax legacy enum checks for decision graphs.

The original init SQL restricted entity and relationship types to the
social-simulation vocabulary.  Decision-graph projects use the same tables
for domain objects such as orders, offers, constraints and plans, so those
legacy checks must be removed on older databases as well.

Revision ID: b8d1e2f3a4c5
Revises: 47b5ff4f7600
"""

from alembic import op

revision: str = "b8d1e2f3a4c5"
down_revision: str = "47b5ff4f7600"


def _drop_legacy_check(table: str, column: str) -> None:
    # Match by referenced column so existing DBs with slightly different
    # constraint names are handled.  Do not recreate the old checks in
    # downgrade: narrowing them would fail on already-valid decision data.
    op.execute(
        f"""
        DO $$
        DECLARE cname TEXT;
        BEGIN
          IF to_regclass('{table}') IS NULL THEN RETURN; END IF;
          FOR cname IN
            SELECT conname FROM pg_constraint
            WHERE conrelid = '{table}'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%{column}%'
          LOOP
            EXECUTE format('ALTER TABLE {table} DROP CONSTRAINT IF EXISTS %I', cname);
          END LOOP;
        END $$;
        """
    )


def upgrade() -> None:
    _drop_legacy_check("documents", "source_type")
    _drop_legacy_check("entities", "entity_type")
    _drop_legacy_check("relationships", "relation_type")


def downgrade() -> None:
    # Existing decision data uses the expanded vocabularies, so restoring the
    # narrow legacy checks would make a normal downgrade fail.
    op.execute("SELECT 1")
