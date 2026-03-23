import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.branch import HypothesisBranch
from app.models.branch import Intervention


def create_intervention(
    db: Session,
    *,
    project_id: uuid.UUID,
    run_id: uuid.UUID | None,
    branch_id: uuid.UUID | None,
    target_round_no: int | None,
    intervention_type: str,
    title: str,
    raw_input: str,
    normalized_json: dict,
    impact_scope_json: dict,
    status: str = "pending",
    commit: bool = True,
) -> Intervention:
    item = Intervention(
        id=uuid.uuid4(),
        project_id=project_id,
        run_id=run_id,
        branch_id=branch_id,
        target_round_no=target_round_no,
        intervention_type=intervention_type,
        title=title,
        raw_input=raw_input,
        normalized_json=normalized_json,
        impact_scope_json=impact_scope_json,
        status=status,
    )
    db.add(item)
    if commit:
        db.commit()
        db.refresh(item)
    else:
        db.flush()
    return item


def get_intervention(db: Session, intervention_id: uuid.UUID) -> Intervention | None:
    return db.get(Intervention, intervention_id)


def list_interventions(db: Session, project_id: uuid.UUID) -> list[Intervention]:
    rows = db.execute(
        text(
            """
            SELECT
              id, project_id, run_id, branch_id, target_round_no, intervention_type, title,
              raw_input, normalized_json, impact_scope_json, status, created_at, applied_at
            FROM interventions
            WHERE project_id = :project_id
            ORDER BY created_at DESC
            """
        ),
        {"project_id": str(project_id)},
    ).mappings().all()
    return [
        Intervention(
            id=row["id"],
            project_id=row["project_id"],
            run_id=row["run_id"],
            branch_id=row["branch_id"],
            target_round_no=row["target_round_no"],
            intervention_type=row["intervention_type"],
            title=row["title"],
            raw_input=row["raw_input"],
            normalized_json=row["normalized_json"],
            impact_scope_json=row["impact_scope_json"],
            status=row["status"],
            created_at=row["created_at"],
            applied_at=row["applied_at"],
        )
        for row in rows
    ]


def create_branch(
    db: Session,
    *,
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    source_state_id: uuid.UUID | None,
    branch_name: str,
    trigger_type: str,
    trigger_round_no: int,
    trigger_reason: str | None,
    probability_score: float | None,
    risk_score: float | None,
    branch_status: str = "generated",
    branch_summary: dict | None = None,
    commit: bool = True,
) -> HypothesisBranch:
    item = HypothesisBranch(
        id=uuid.uuid4(),
        project_id=project_id,
        run_id=run_id,
        source_state_id=source_state_id,
        branch_name=branch_name,
        trigger_type=trigger_type,
        trigger_round_no=trigger_round_no,
        trigger_reason=trigger_reason,
        probability_score=probability_score,
        risk_score=risk_score,
        branch_status=branch_status,
        branch_summary=branch_summary or {},
    )
    db.add(item)
    if commit:
        db.commit()
        db.refresh(item)
    else:
        db.flush()
    return item


def get_branch(db: Session, branch_id: uuid.UUID) -> HypothesisBranch | None:
    return db.get(HypothesisBranch, branch_id)


def list_branches(db: Session, project_id: uuid.UUID, run_id: uuid.UUID | None = None) -> list[HypothesisBranch]:
    base_sql = """
        SELECT
          id, project_id, run_id, parent_branch_id, source_state_id, branch_name, trigger_type,
          trigger_round_no, trigger_reason, probability_score, risk_score, branch_status,
          branch_summary, created_at
        FROM hypothesis_branches
        WHERE project_id = :project_id
    """
    params: dict[str, str] = {"project_id": str(project_id)}
    if run_id:
        base_sql += " AND run_id = :run_id"
        params["run_id"] = str(run_id)
    base_sql += " ORDER BY created_at DESC"
    rows = db.execute(text(base_sql), params).mappings().all()
    return [
        HypothesisBranch(
            id=row["id"],
            project_id=row["project_id"],
            run_id=row["run_id"],
            parent_branch_id=row["parent_branch_id"],
            source_state_id=row["source_state_id"],
            branch_name=row["branch_name"],
            trigger_type=row["trigger_type"],
            trigger_round_no=row["trigger_round_no"],
            trigger_reason=row["trigger_reason"],
            probability_score=float(row["probability_score"]) if row["probability_score"] is not None else None,
            risk_score=float(row["risk_score"]) if row["risk_score"] is not None else None,
            branch_status=row["branch_status"],
            branch_summary=row["branch_summary"],
            created_at=row["created_at"],
        )
        for row in rows
    ]


def mark_intervention_applied(db: Session, intervention: Intervention, branch_id: uuid.UUID) -> Intervention:
    intervention.branch_id = branch_id
    intervention.status = "applied"
    intervention.applied_at = datetime.utcnow()
    db.flush()
    return intervention
