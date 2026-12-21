"""Drop superseded uniqueness constraints on old preview schemas.

Older init SQL kept entity_code/relation_code/condition unique.  The current
model uses content-based graph dedup keys and allows repeated comparisons
from a restored state with the same effective condition.

Revision ID: c7f2a9e1d3b4
Revises: b8d1e2f3a4c5
"""

from alembic import op

revision: str = "c7f2a9e1d3b4"
down_revision: str = "b8d1e2f3a4c5"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE IF EXISTS entities "
        "DROP CONSTRAINT IF EXISTS entities_project_id_entity_code_key"
    )
    op.execute(
        "ALTER TABLE IF EXISTS relationships "
        "DROP CONSTRAINT IF EXISTS relationships_project_id_relation_code_key"
    )
    op.execute(
        "ALTER TABLE IF EXISTS industry_comparisons "
        "DROP CONSTRAINT IF EXISTS uq_industry_comparison_condition"
    )


def downgrade() -> None:
    # Restoring these uniqueness rules would reject already-valid graph rows
    # and repeated decision histories on a populated database.
    op.execute("SELECT 1")
