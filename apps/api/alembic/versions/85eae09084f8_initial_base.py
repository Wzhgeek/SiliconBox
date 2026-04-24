"""Initial base — marker revision for an existing database.

This migration deliberately does nothing.  The database schema was bootstrapped
by SQLAlchemy `Base.metadata.create_all()` and fine-tuned by
`_apply_schema_patches()` before Alembic was introduced.

Mark this revision as the head to start tracking future migrations from here:
    alembic stamp head
"""

revision: str = "85eae09084f8"
down_revision: str | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
