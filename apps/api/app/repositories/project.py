import uuid
from datetime import datetime

from sqlalchemy import func
from sqlalchemy import or_
from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.project import Document
from app.models.project import Job
from app.models.project import Project
from app.repositories.pagination import decode_cursor


def list_projects(
    db: Session,
    *,
    cursor: str | None = None,
    limit: int = 50,
) -> tuple[list[Project], bool, str | None]:
    """List projects with optional cursor-based pagination.

    Returns (items, has_more, next_cursor).
    When cursor is None, returns all items with has_more=False (backwards compatible).
    """
    stmt = select(Project).order_by(Project.created_at.desc())

    if cursor is not None:
        decoded = decode_cursor(cursor)
        if decoded:
            last_created_at = decoded.get("last_created_at")
            last_id = decoded.get("last_id")
            if last_created_at and last_id:
                stmt = stmt.where(
                    or_(
                        Project.created_at < last_created_at,
                        (Project.created_at == last_created_at) & (Project.id < last_id),
                    )
                )
        stmt = stmt.limit(limit + 1)
    # When cursor is None, no limit is applied — returns all rows (backwards compatible).

    rows = list(db.scalars(stmt).all())

    if cursor is None:
        return rows, False, None

    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor: str | None = None

    if has_more:
        from app.repositories.pagination import encode_cursor
        last = items[-1]
        next_cursor = encode_cursor({
            "last_created_at": last.created_at.isoformat(),
            "last_id": str(last.id),
        })

    return items, has_more, next_cursor


def get_project(db: Session, project_id: uuid.UUID) -> Project | None:
    return db.get(Project, project_id)


def create_project(
    db: Session,
    *,
    code: str,
    name: str,
    scenario_type: str,
    description: str | None,
    demo_dataset_code: str | None,
) -> Project:
    project = Project(
        id=uuid.uuid4(),
        code=code,
        name=name,
        scenario_type=scenario_type,
        status="draft",
        description=description,
        demo_dataset_code=demo_dataset_code,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(
    db: Session,
    project: Project,
    *,
    name: str | None = None,
    description: str | None = None,
    status: str | None = None,
    demo_dataset_code: str | None = None,
) -> Project:
    if name is not None:
        project.name = name
    if description is not None:
        project.description = description
    if status is not None:
        project.status = status
    if demo_dataset_code is not None:
        project.demo_dataset_code = demo_dataset_code
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project) -> None:
    db.delete(project)
    db.commit()


def create_document(
    db: Session,
    *,
    project_id: uuid.UUID,
    name: str,
    source_type: str,
    file_type: str,
    storage_path: str,
    content_text: str | None,
    meta_json: dict,
    parse_status: str | None = None,
    parse_error: str | None = None,
) -> Document:
    resolved_parse_status = parse_status or ("success" if content_text else "pending")
    document = Document(
        id=uuid.uuid4(),
        project_id=project_id,
        name=name,
        source_type=source_type,
        file_type=file_type,
        storage_path=storage_path,
        content_text=content_text,
        parse_status=resolved_parse_status,
        parse_error=parse_error,
        meta_json=meta_json,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


def list_documents(db: Session, project_id: uuid.UUID) -> list[Document]:
    stmt = (
        select(Document)
        .where(Document.project_id == project_id)
        .order_by(Document.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_document(db: Session, project_id: uuid.UUID, document_id: uuid.UUID) -> Document | None:
    stmt = (
        select(Document)
        .where(Document.project_id == project_id, Document.id == document_id)
    )
    return db.scalar(stmt)


def delete_document(db: Session, document: Document) -> None:
    db.delete(document)
    db.commit()


def create_job(
    db: Session,
    *,
    project_id: uuid.UUID,
    job_type: str,
    status: str = "queued",
    progress: float = 0,
    request_json: dict | None = None,
    result_json: dict | None = None,
    error_message: str | None = None,
    started_at: datetime | None = None,
    finished_at: datetime | None = None,
) -> Job:
    job = Job(
        id=uuid.uuid4(),
        project_id=project_id,
        job_type=job_type,
        status=status,
        progress=progress,
        request_json=request_json or {},
        result_json=result_json or {},
        error_message=error_message,
        started_at=started_at,
        finished_at=finished_at,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_job(db: Session, job_id: uuid.UUID) -> Job | None:
    return db.get(Job, job_id)


def update_job_status(
    db: Session,
    *,
    job_id: uuid.UUID,
    status: str,
    progress: float | None = None,
    error_message: str | None = None,
    finished_at: datetime | None = None,
) -> None:
    """Update job status using raw SQL (cross-session safe)."""
    sets = ["status = :status"]
    params: dict = {"job_id": str(job_id), "status": status}
    if progress is not None:
        sets.append("progress = :progress")
        params["progress"] = progress
    if error_message is not None:
        sets.append("error_message = :error_message")
        params["error_message"] = error_message
    if finished_at is not None:
        sets.append("finished_at = :finished_at")
        params["finished_at"] = finished_at
    db.execute(
        text(f"UPDATE jobs SET {', '.join(sets)} WHERE id = :job_id"),
        params,
    )
    db.commit()


def list_running_jobs(db: Session, project_id: uuid.UUID, job_type: str | None = None) -> list[Job]:
    """List running jobs for a project, optionally filtered by job_type."""
    stmt = select(Job).where(
        Job.project_id == project_id,
        Job.status == "running",
    )
    if job_type:
        stmt = stmt.where(Job.job_type == job_type)
    return list(db.scalars(stmt).all())


def project_summary_counts(db: Session, project_id: uuid.UUID) -> dict[str, int]:
    counts = db.execute(
        text(
            """
            SELECT
              (SELECT count(*) FROM documents WHERE project_id = :project_id) AS document_count,
              (SELECT count(*) FROM jobs WHERE project_id = :project_id) AS job_count,
              (SELECT count(*) FROM entities WHERE project_id = :project_id) AS entity_count,
              (SELECT count(*) FROM relationships WHERE project_id = :project_id) AS relationship_count,
              (SELECT count(*) FROM agents WHERE project_id = :project_id) AS agent_count,
              (SELECT count(*) FROM simulation_runs WHERE project_id = :project_id) AS simulation_run_count,
              (SELECT count(*) FROM hypothesis_branches WHERE project_id = :project_id) AS branch_count,
              (SELECT count(*) FROM interventions WHERE project_id = :project_id) AS intervention_count
            """
        ),
        {"project_id": str(project_id)},
    ).mappings().one()
    return {
        key: int(value or 0)
        for key, value in dict(counts).items()
    }
