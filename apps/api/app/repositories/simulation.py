import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.simulation import SimulationRun
from app.models.simulation import WorldState
from app.models.timeline import TimelineEvent
from app.repositories.pagination import decode_cursor
from app.repositories.pagination import encode_cursor


def _row_to_simulation_run(row) -> SimulationRun:
    return SimulationRun(
        id=row["id"],
        project_id=row["project_id"],
        parent_run_id=row["parent_run_id"],
        based_on_branch_id=row["based_on_branch_id"],
        run_name=row["run_name"],
        scenario_type=row["scenario_type"],
        scenario_id=row["scenario_id"],
        scenario_version_no=row["scenario_version_no"],
        status=row["status"],
        max_rounds=row["max_rounds"],
        current_round=row["current_round"],
        stop_reason=row["stop_reason"],
        config_json=row["config_json"],
        summary_json=row["summary_json"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )


def list_simulation_runs(
    db: Session,
    *,
    project_id: uuid.UUID,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[SimulationRun], bool, str | None]:
    """List simulation runs with optional cursor-based pagination.

    Returns (items, has_more, next_cursor).
    When cursor is None, returns all items with has_more=False (backwards compatible).
    """
    params: dict = {"project_id": str(project_id)}
    where_extra = ""
    limit_clause = ""
    effective_limit = limit

    if cursor is not None:
        decoded = decode_cursor(cursor)
        if decoded:
            last_created_at = decoded.get("last_created_at")
            last_id = decoded.get("last_id")
            if last_created_at and last_id:
                where_extra = (
                    "  AND (created_at < :last_created_at"
                    "       OR (created_at = :last_created_at AND id < :last_id))"
                )
                params["last_created_at"] = last_created_at
                params["last_id"] = last_id
        effective_limit = limit + 1
        limit_clause = "LIMIT :limit"
        params["limit"] = effective_limit

    stmt = text(
        f"""
        SELECT
          id, project_id, parent_run_id, based_on_branch_id, run_name, scenario_type, scenario_id,
          scenario_version_no, status,
          max_rounds, current_round, stop_reason, config_json, summary_json, created_at, started_at, finished_at
        FROM simulation_runs
        WHERE project_id = :project_id
        {where_extra}
        ORDER BY created_at DESC
        {limit_clause}
        """
    )
    rows = db.execute(stmt, params).mappings().all()

    if cursor is None:
        return [_row_to_simulation_run(row) for row in rows], False, None

    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor: str | None = None

    if has_more:
        last_row = items[-1]
        next_cursor = encode_cursor({
            "last_created_at": last_row["created_at"].isoformat(),
            "last_id": str(last_row["id"]),
        })

    runs = [_row_to_simulation_run(row) for row in items]
    return runs, has_more, next_cursor


def create_simulation_run(
    db: Session,
    *,
    project_id: uuid.UUID,
    run_name: str,
    scenario_type: str,
    scenario_id: uuid.UUID | None,
    scenario_version_no: int | None,
    max_rounds: int,
    config_json: dict,
    summary_json: dict,
    status: str = "queued",
    current_round: int = 0,
    stop_reason: str | None = None,
    parent_run_id: uuid.UUID | None = None,
    based_on_branch_id: uuid.UUID | None = None,
    started_at: datetime | None = None,
    finished_at: datetime | None = None,
    commit: bool = True,
) -> SimulationRun:
    run = SimulationRun(
        id=uuid.uuid4(),
        project_id=project_id,
        parent_run_id=parent_run_id,
        based_on_branch_id=based_on_branch_id,
        run_name=run_name,
        scenario_type=scenario_type,
        scenario_id=scenario_id,
        scenario_version_no=scenario_version_no,
        status=status,
        max_rounds=max_rounds,
        current_round=current_round,
        stop_reason=stop_reason,
        config_json=config_json,
        summary_json=summary_json,
        started_at=started_at,
        finished_at=finished_at,
    )
    db.add(run)
    if commit:
        db.commit()
        db.refresh(run)
    else:
        db.flush()
    return run


def create_world_states(db: Session, states: list[WorldState], commit: bool = True) -> list[WorldState]:
    db.add_all(states)
    if commit:
        db.commit()
        for item in states:
            db.refresh(item)
    else:
        db.flush()
    return states


def create_simulation_timeline_events(db: Session, events: list[TimelineEvent], commit: bool = True) -> list[TimelineEvent]:
    db.add_all(events)
    if commit:
        db.commit()
        for item in events:
            db.refresh(item)
    else:
        db.flush()
    return events


def get_simulation_run(db: Session, run_id: uuid.UUID) -> SimulationRun | None:
    return db.get(SimulationRun, run_id)


def get_running_simulation_run(db: Session, project_id: uuid.UUID) -> SimulationRun | None:
    """Return the most recent running simulation run for the project, if any."""
    stmt = text(
        """
        SELECT
          id, project_id, parent_run_id, based_on_branch_id, run_name, scenario_type, scenario_id,
          scenario_version_no, status,
          max_rounds, current_round, stop_reason, config_json, summary_json, created_at, started_at, finished_at
        FROM simulation_runs
        WHERE project_id = :project_id AND status = 'running'
        ORDER BY created_at DESC
        LIMIT 1
        """
    )
    row = db.execute(stmt, {"project_id": str(project_id)}).mappings().first()
    if not row:
        return None
    return _row_to_simulation_run(row)


def update_simulation_run(db: Session, item: SimulationRun) -> SimulationRun:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_simulation_run(db: Session, item: SimulationRun) -> None:
    db.delete(item)
    db.commit()


def update_simulation_run_status(
    db: Session,
    *,
    run_id: uuid.UUID,
    status: str,
    stop_reason: str | None = None,
    finished_at: datetime | None = None,
) -> None:
    """Update simulation run status using raw SQL (cross-session safe)."""
    sets = ["status = :status"]
    params: dict = {"run_id": str(run_id), "status": status}
    if stop_reason is not None:
        sets.append("stop_reason = :stop_reason")
        params["stop_reason"] = stop_reason
    if finished_at is not None:
        sets.append("finished_at = :finished_at")
        params["finished_at"] = finished_at
    db.execute(
        text(f"UPDATE simulation_runs SET {', '.join(sets)} WHERE id = :run_id"),
        params,
    )
    db.commit()


def find_rerun_by_branch_id(db: Session, branch_id: uuid.UUID) -> SimulationRun | None:
    stmt = text(
        """
        SELECT
          id, project_id, parent_run_id, based_on_branch_id, run_name, scenario_type, scenario_id,
          scenario_version_no, status,
          max_rounds, current_round, stop_reason, config_json, summary_json, created_at, started_at, finished_at
        FROM simulation_runs
        WHERE based_on_branch_id = :branch_id
        ORDER BY created_at DESC
        LIMIT 1
        """
    )
    row = db.execute(stmt, {"branch_id": str(branch_id)}).mappings().first()
    if not row:
        return None
    return SimulationRun(
        id=row["id"],
        project_id=row["project_id"],
        parent_run_id=row["parent_run_id"],
        based_on_branch_id=row["based_on_branch_id"],
        run_name=row["run_name"],
        scenario_type=row["scenario_type"],
        scenario_id=row["scenario_id"],
        scenario_version_no=row["scenario_version_no"],
        status=row["status"],
        max_rounds=row["max_rounds"],
        current_round=row["current_round"],
        stop_reason=row["stop_reason"],
        config_json=row["config_json"],
        summary_json=row["summary_json"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )


def list_world_states(db: Session, run_id: uuid.UUID) -> list[WorldState]:
    stmt = text(
        """
        SELECT id, project_id, run_id, branch_id, round_no, snapshot_json, state_hash, is_checkpoint, created_at
        FROM world_states
        WHERE run_id = :run_id
        ORDER BY round_no ASC
        """
    )
    rows = db.execute(stmt, {"run_id": str(run_id)}).mappings().all()
    return [
        WorldState(
            id=row["id"],
            project_id=row["project_id"],
            run_id=row["run_id"],
            branch_id=row["branch_id"],
            round_no=row["round_no"],
            snapshot_json=row["snapshot_json"],
            state_hash=row["state_hash"],
            is_checkpoint=row["is_checkpoint"],
            created_at=row["created_at"],
        )
        for row in rows
    ]


def list_run_timeline_events(db: Session, run_id: uuid.UUID) -> list[TimelineEvent]:
    stmt = text(
        """
        SELECT
          id, project_id, run_id, branch_id, event_code, event_type, title, description,
          happened_at_label, happened_at_ts, round_no, importance_score, cause_event_ids,
          related_entity_ids, payload_json, created_at
        FROM timeline_events
        WHERE run_id = :run_id
        ORDER BY round_no ASC, created_at ASC
        """
    )
    rows = db.execute(stmt, {"run_id": str(run_id)}).mappings().all()
    return [
        TimelineEvent(
            id=row["id"],
            project_id=row["project_id"],
            run_id=row["run_id"],
            branch_id=row["branch_id"],
            event_code=row["event_code"],
            event_type=row["event_type"],
            title=row["title"],
            description=row["description"],
            happened_at_label=row["happened_at_label"],
            happened_at_ts=row["happened_at_ts"],
            round_no=row["round_no"],
            importance_score=float(row["importance_score"]) if row["importance_score"] is not None else None,
            cause_event_ids=row["cause_event_ids"],
            related_entity_ids=row["related_entity_ids"],
            payload_json=row["payload_json"],
            created_at=row["created_at"],
        )
        for row in rows
    ]
