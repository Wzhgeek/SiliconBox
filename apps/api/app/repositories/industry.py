from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.industry import IndustryAction
from app.models.industry import IndustryAuditEvent
from app.models.industry import IndustryComparison
from app.models.industry import IndustryDecision
from app.models.industry import IndustryDraft
from app.models.industry import IndustryOutcome
from app.models.industry import IndustryReport
from app.models.industry import IndustryReview
from app.models.industry import IndustrySnapshot
from app.models.industry import IndustrySource
from app.models.industry import IndustryState


def _project_scoped(db: Session, model: Any, project_id: uuid.UUID, **filters: Any) -> Any | None:
    stmt = select(model).where(model.project_id == project_id)
    for key, value in filters.items():
        stmt = stmt.where(getattr(model, key) == value)
    return db.scalars(stmt).first()


def get_draft(db: Session, project_id: uuid.UUID, draft_id: uuid.UUID) -> IndustryDraft | None:
    return _project_scoped(db, IndustryDraft, project_id, id=draft_id)


def list_drafts(db: Session, project_id: uuid.UUID) -> list[IndustryDraft]:
    return list(db.scalars(select(IndustryDraft).where(IndustryDraft.project_id == project_id).order_by(IndustryDraft.updated_at.desc())).all())


def get_snapshot(db: Session, project_id: uuid.UUID, snapshot_id: uuid.UUID) -> IndustrySnapshot | None:
    return _project_scoped(db, IndustrySnapshot, project_id, id=snapshot_id)


def list_snapshots(db: Session, project_id: uuid.UUID) -> list[IndustrySnapshot]:
    return list(db.scalars(select(IndustrySnapshot).where(IndustrySnapshot.project_id == project_id).order_by(IndustrySnapshot.version.desc())).all())


def get_state(db: Session, project_id: uuid.UUID, state_id: uuid.UUID) -> IndustryState | None:
    return _project_scoped(db, IndustryState, project_id, id=state_id)


def list_states(db: Session, project_id: uuid.UUID, snapshot_id: uuid.UUID) -> list[IndustryState]:
    return list(db.scalars(select(IndustryState).where(IndustryState.project_id == project_id, IndustryState.snapshot_id == snapshot_id).order_by(IndustryState.created_at.asc())).all())


def get_comparison(db: Session, project_id: uuid.UUID, comparison_id: uuid.UUID) -> IndustryComparison | None:
    return _project_scoped(db, IndustryComparison, project_id, id=comparison_id)


def list_comparisons(db: Session, project_id: uuid.UUID, snapshot_id: uuid.UUID | None = None, limit: int = 50) -> list[IndustryComparison]:
    stmt = select(IndustryComparison).where(IndustryComparison.project_id == project_id)
    if snapshot_id:
        stmt = stmt.where(IndustryComparison.snapshot_id == snapshot_id)
    return list(db.scalars(stmt.order_by(IndustryComparison.created_at.desc()).limit(limit)).all())


def get_decision(db: Session, project_id: uuid.UUID, decision_id: uuid.UUID) -> IndustryDecision | None:
    return _project_scoped(db, IndustryDecision, project_id, id=decision_id)


def get_decision_by_comparison(db: Session, project_id: uuid.UUID, comparison_id: uuid.UUID) -> IndustryDecision | None:
    return _project_scoped(db, IndustryDecision, project_id, comparison_id=comparison_id)


def list_decisions(db: Session, project_id: uuid.UUID) -> list[IndustryDecision]:
    return list(db.scalars(select(IndustryDecision).where(IndustryDecision.project_id == project_id).order_by(IndustryDecision.created_at.desc())).all())


def list_actions(db: Session, project_id: uuid.UUID, decision_id: uuid.UUID) -> list[IndustryAction]:
    return list(db.scalars(select(IndustryAction).where(IndustryAction.project_id == project_id, IndustryAction.decision_id == decision_id).order_by(IndustryAction.created_at.asc())).all())


def get_action(db: Session, project_id: uuid.UUID, action_id: uuid.UUID) -> IndustryAction | None:
    return _project_scoped(db, IndustryAction, project_id, id=action_id)


def list_outcomes(db: Session, project_id: uuid.UUID, decision_id: uuid.UUID) -> list[IndustryOutcome]:
    return list(db.scalars(select(IndustryOutcome).where(IndustryOutcome.project_id == project_id, IndustryOutcome.decision_id == decision_id).order_by(IndustryOutcome.created_at.asc())).all())


def list_reviews(db: Session, project_id: uuid.UUID, comparison_id: uuid.UUID) -> list[IndustryReview]:
    return list(db.scalars(select(IndustryReview).where(IndustryReview.project_id == project_id, IndustryReview.comparison_id == comparison_id).order_by(IndustryReview.created_at.asc())).all())


def get_report(db: Session, project_id: uuid.UUID, report_id: uuid.UUID) -> IndustryReport | None:
    return _project_scoped(db, IndustryReport, project_id, id=report_id)


def list_reports(db: Session, project_id: uuid.UUID) -> list[IndustryReport]:
    return list(db.scalars(select(IndustryReport).where(IndustryReport.project_id == project_id).order_by(IndustryReport.created_at.desc())).all())


def list_sources(db: Session, project_id: uuid.UUID, snapshot_id: uuid.UUID) -> list[IndustrySource]:
    return list(db.scalars(select(IndustrySource).where(IndustrySource.project_id == project_id, IndustrySource.snapshot_id == snapshot_id).order_by(IndustrySource.span_key.asc())).all())


def list_audit(db: Session, project_id: uuid.UUID, limit: int = 100) -> list[IndustryAuditEvent]:
    return list(db.scalars(select(IndustryAuditEvent).where(IndustryAuditEvent.project_id == project_id).order_by(IndustryAuditEvent.created_at.desc()).limit(limit)).all())


def add_audit(db: Session, *, project_id: uuid.UUID, actor: str, action: str, entity_type: str, entity_id: str | uuid.UUID, detail: dict[str, Any] | None = None) -> IndustryAuditEvent:
    event = IndustryAuditEvent(project_id=project_id, actor=actor, action=action, entity_type=entity_type, entity_id=str(entity_id), detail_json=detail or {})
    db.add(event)
    return event
