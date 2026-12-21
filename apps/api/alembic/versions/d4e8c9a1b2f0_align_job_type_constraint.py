"""Align job_type writes and the PostgreSQL check constraint.

Revision ID: d4e8c9a1b2f0
Revises: c1d9f4b3a2e1
"""

from alembic import op

revision: str = "d4e8c9a1b2f0"
down_revision: str = "c1d9f4b3a2e1"


def upgrade() -> None:
    # The init SQL limited jobs to `simulate`, while the application writes
    # `simulation`. Keep both names for compatibility and allow the additive
    # industrial job kinds. The DO block is intentionally idempotent.
    op.execute(
        """
        DO $$
        DECLARE cname TEXT;
        BEGIN
          IF to_regclass('jobs') IS NULL THEN RETURN; END IF;
          FOR cname IN
            SELECT conname FROM pg_constraint
            WHERE conrelid = 'jobs'::regclass
              AND contype = 'c'
              AND pg_get_constraintdef(oid) ILIKE '%job_type%'
          LOOP
            EXECUTE format('ALTER TABLE jobs DROP CONSTRAINT IF EXISTS %I', cname);
          END LOOP;
          IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'jobs'::regclass
              AND conname = 'ck_jobs_job_type_allowed'
          ) THEN
            ALTER TABLE jobs ADD CONSTRAINT ck_jobs_job_type_allowed
            CHECK (job_type IN ('parse','extract','graph_sync','agent_init','simulate','simulation','report','industry_import','industry_review','industry_report'));
          END IF;
        END $$;
        """
    )


def downgrade() -> None:
    # Refuse to destroy data written under the widened constraint. The
    # compatibility widening is intentionally forward-only in practice.
    op.execute("SELECT 1")
