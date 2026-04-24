"""Add graph dedup keys and unique constraints.

Revision ID: c1d9f4b3a2e1
Revises: 0bae68b849f3
"""

from alembic import op

revision: str = "c1d9f4b3a2e1"
down_revision: str = "0bae68b849f3"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE IF EXISTS entities "
        "ADD COLUMN IF NOT EXISTS dedup_key VARCHAR(255) NOT NULL DEFAULT ''"
    )
    op.execute(
        "ALTER TABLE IF EXISTS relationships "
        "ADD COLUMN IF NOT EXISTS dedup_key VARCHAR(255) NOT NULL DEFAULT ''"
    )

    op.execute(
        """
        UPDATE entities
        SET dedup_key = LOWER(
            REGEXP_REPLACE(
                CONCAT_WS('|',
                    COALESCE(NULLIF(BTRIM(entity_type), ''), 'unknown'),
                    COALESCE(
                        NULLIF(BTRIM(name), ''),
                        NULLIF(BTRIM(summary), ''),
                        NULLIF(BTRIM(entity_code), ''),
                        'unknown'
                    )
                ),
                '\\s+',
                ' ',
                'g'
            )
        )
        WHERE dedup_key = '' OR dedup_key IS NULL
        """
    )
    op.execute(
        """
        UPDATE relationships
        SET dedup_key = LOWER(
            REGEXP_REPLACE(
                CONCAT_WS('|',
                    from_entity_id::text,
                    to_entity_id::text,
                    COALESCE(NULLIF(BTRIM(relation_type), ''), 'unknown'),
                    COALESCE(NULLIF(BTRIM(directionality), ''), 'directed')
                ),
                '\\s+',
                ' ',
                'g'
            )
        )
        WHERE dedup_key = '' OR dedup_key IS NULL
        """
    )

    op.execute(
        """
        WITH ranked AS (
          SELECT id,
                 project_id,
                 dedup_key,
                 FIRST_VALUE(id) OVER (
                    PARTITION BY project_id, dedup_key
                    ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST, id DESC
                 ) AS canonical_id,
                 ROW_NUMBER() OVER (
                    PARTITION BY project_id, dedup_key
                    ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST, id DESC
                 ) AS rn
          FROM entities
        )
        UPDATE relationships rel
        SET from_entity_id = ranked.canonical_id
        FROM ranked
        WHERE rel.from_entity_id = ranked.id AND ranked.rn > 1
        """
    )
    op.execute(
        """
        WITH ranked AS (
          SELECT id,
                 project_id,
                 dedup_key,
                 FIRST_VALUE(id) OVER (
                    PARTITION BY project_id, dedup_key
                    ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST, id DESC
                 ) AS canonical_id,
                 ROW_NUMBER() OVER (
                    PARTITION BY project_id, dedup_key
                    ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST, id DESC
                 ) AS rn
          FROM entities
        )
        UPDATE relationships rel
        SET to_entity_id = ranked.canonical_id
        FROM ranked
        WHERE rel.to_entity_id = ranked.id AND ranked.rn > 1
        """
    )
    op.execute(
        """
        WITH ranked AS (
          SELECT id,
                 ROW_NUMBER() OVER (
                    PARTITION BY project_id, dedup_key
                    ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST, id DESC
                 ) AS rn
          FROM entities
        )
        DELETE FROM entities e
        USING ranked r
        WHERE e.id = r.id AND r.rn > 1
        """
    )
    op.execute(
        """
        UPDATE relationships
        SET dedup_key = LOWER(
            REGEXP_REPLACE(
                CONCAT_WS('|',
                    from_entity_id::text,
                    to_entity_id::text,
                    COALESCE(NULLIF(BTRIM(relation_type), ''), 'unknown'),
                    COALESCE(NULLIF(BTRIM(directionality), ''), 'directed')
                ),
                '\\s+',
                ' ',
                'g'
            )
        )
        """
    )
    op.execute(
        """
        WITH ranked AS (
          SELECT id,
                 ROW_NUMBER() OVER (
                    PARTITION BY project_id, dedup_key
                    ORDER BY updated_at DESC NULLS LAST, created_at DESC NULLS LAST, id DESC
                 ) AS rn
          FROM relationships
        )
        DELETE FROM relationships rel
        USING ranked r
        WHERE rel.id = r.id AND r.rn > 1
        """
    )

    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_entities_project_dedup_key "
        "ON entities(project_id, dedup_key)"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_relationships_project_dedup_key "
        "ON relationships(project_id, dedup_key)"
    )


def downgrade() -> None:
    op.drop_index("uq_relationships_project_dedup_key", table_name="relationships", if_exists=True)
    op.drop_index("uq_entities_project_dedup_key", table_name="entities", if_exists=True)
    op.execute("ALTER TABLE IF EXISTS relationships DROP COLUMN IF EXISTS dedup_key")
    op.execute("ALTER TABLE IF EXISTS entities DROP COLUMN IF EXISTS dedup_key")
