from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Index
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Text
from sqlalchemy import UniqueConstraint
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from app.models.base import Base


class IndustryDraft(Base):
    __tablename__ = "industry_drafts"
    __table_args__ = (Index("ix_industry_drafts_project_status", "project_id", "status"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    template_code: Mapped[str | None] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="rules")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    data_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    sources_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    field_state_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    assumptions_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    document_ids_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    updated_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class IndustrySnapshot(Base):
    __tablename__ = "industry_snapshots"
    __table_args__ = (
        UniqueConstraint("project_id", "template_code", "version", name="uq_industry_snapshot_version"),
        Index("ix_industry_snapshots_project", "project_id", "frozen_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    draft_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_drafts.id", ondelete="SET NULL"))
    template_code: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    rules_version: Mapped[str] = mapped_column(String(64), nullable=False)
    data_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    sources_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    assumptions_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    field_state_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    frozen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustrySource(Base):
    __tablename__ = "industry_sources"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "span_key", name="uq_industry_source_span"),
        Index("ix_industry_sources_project", "project_id", "snapshot_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_snapshots.id", ondelete="CASCADE"), nullable=False)
    document_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"))
    span_key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    source_ref: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    locator_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="located")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryState(Base):
    __tablename__ = "industry_states"
    __table_args__ = (
        UniqueConstraint("project_id", "snapshot_id", "state_key", name="uq_industry_state_key"),
        Index("ix_industry_states_project_snapshot", "project_id", "snapshot_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_snapshots.id", ondelete="CASCADE"), nullable=False)
    parent_state_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_states.id", ondelete="SET NULL"))
    state_key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(24), nullable=False)
    event_ids_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryComparison(Base):
    __tablename__ = "industry_comparisons"
    __table_args__ = (
        Index("ix_industry_comparisons_project_snapshot", "project_id", "snapshot_id", "created_at"),
        Index("ix_industry_comparisons_condition", "snapshot_id", "state_id", "condition_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_snapshots.id", ondelete="CASCADE"), nullable=False)
    source_state_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_states.id", ondelete="SET NULL"))
    state_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_states.id", ondelete="RESTRICT"), nullable=False)
    parent_comparison_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_comparisons.id", ondelete="SET NULL"))
    condition_key: Mapped[str] = mapped_column(String(128), nullable=False)
    conditions_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    objective_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="rules")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    recommended_code: Mapped[str | None] = mapped_column(String(8))
    rules_version: Mapped[str] = mapped_column(String(64), nullable=False)
    result_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryComparisonOption(Base):
    __tablename__ = "industry_comparison_options"
    __table_args__ = (UniqueConstraint("comparison_id", "code", name="uq_industry_option_code"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    comparison_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_comparisons.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(8), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    delivery: Mapped[int] = mapped_column(Integer, nullable=False)
    gap: Mapped[int] = mapped_column(Integer, nullable=False)
    cost_fen: Mapped[int] = mapped_column(Integer, nullable=False)
    eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rank: Mapped[int | None] = mapped_column(Integer)
    recommended: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allocation_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    formulas_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    reasons_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryReview(Base):
    __tablename__ = "industry_reviews"
    __table_args__ = (Index("ix_industry_reviews_comparison", "comparison_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    comparison_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_comparisons.id", ondelete="CASCADE"), nullable=False)
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="rules")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    proposals_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    notice: Mapped[str] = mapped_column(Text, nullable=False, default="")
    model_name: Mapped[str | None] = mapped_column(String(128))
    usage_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryDecision(Base):
    __tablename__ = "industry_decisions"
    __table_args__ = (
        UniqueConstraint("comparison_id", name="uq_industry_decision_comparison"),
        Index("ix_industry_decisions_project", "project_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    comparison_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_comparisons.id", ondelete="RESTRICT"), nullable=False)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_snapshots.id", ondelete="RESTRICT"), nullable=False)
    option_code: Mapped[str] = mapped_column(String(8), nullable=False)
    recommended_code: Mapped[str | None] = mapped_column(String(8))
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    operator: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="confirmed")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    result_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryAction(Base):
    __tablename__ = "industry_actions"
    __table_args__ = (Index("ix_industry_actions_decision", "decision_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    decision_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_decisions.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    owner: Mapped[str] = mapped_column(String(96), nullable=False, default="待指定")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    dependency_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    detail_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class IndustryOutcome(Base):
    __tablename__ = "industry_outcomes"
    __table_args__ = (Index("ix_industry_outcomes_decision", "decision_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    decision_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_decisions.id", ondelete="CASCADE"), nullable=False)
    batch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    order_id: Mapped[str | None] = mapped_column(String(96))
    actual_delivery: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    actual_cost_fen: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryReport(Base):
    __tablename__ = "industry_reports"
    __table_args__ = (Index("ix_industry_reports_decision", "decision_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    decision_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_decisions.id", ondelete="CASCADE"), nullable=False)
    comparison_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("industry_comparisons.id", ondelete="RESTRICT"), nullable=False)
    format: Mapped[str] = mapped_column(String(16), nullable=False, default="markdown")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryIdempotencyKey(Base):
    __tablename__ = "industry_idempotency_keys"
    __table_args__ = (
        UniqueConstraint("project_id", "actor", "path", "key", name="uq_industry_idempotency"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    actor: Mapped[str] = mapped_column(String(96), nullable=False)
    path: Mapped[str] = mapped_column(String(256), nullable=False)
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class IndustryAuditEvent(Base):
    __tablename__ = "industry_audit_events"
    __table_args__ = (Index("ix_industry_audit_project", "project_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    actor: Mapped[str] = mapped_column(String(96), nullable=False, default="api-owner")
    action: Mapped[str] = mapped_column(String(96), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(96), nullable=False)
    detail_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
