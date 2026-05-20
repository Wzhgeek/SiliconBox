import uuid
from datetime import datetime

from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import Document
from app.models.project import Job
from app.models.project import Project


def list_projects(db: Session, status: str | None = None) -> list[Project]:
    stmt = select(Project)
    if status is not None:
        stmt = stmt.where(Project.status == status)
    else:
        stmt = stmt.where(Project.status != "archived")
    stmt = stmt.order_by(Project.created_at.desc())
    return list(db.scalars(stmt).all())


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
) -> Document:
    document = Document(
        id=uuid.uuid4(),
        project_id=project_id,
        name=name,
        source_type=source_type,
        file_type=file_type,
        storage_path=storage_path,
        content_text=content_text,
        parse_status="success" if content_text else "pending",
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


def archive_project(db: Session, project_id: uuid.UUID) -> Project | None:
    project = db.get(Project, project_id)
    if not project or project.status == "archived":
        return None
    project.status = "archived"
    db.commit()
    db.refresh(project)
    return project


def restore_project(db: Session, project_id: uuid.UUID) -> Project | None:
    project = db.get(Project, project_id)
    if not project or project.status != "archived":
        return None
    project.status = "draft"
    db.commit()
    db.refresh(project)
    return project


def delete_project_permanently(db: Session, project_id: uuid.UUID) -> bool:
    project = db.get(Project, project_id)
    if not project:
        return False
    db.delete(project)
    db.commit()
    return True


def project_summary_counts(db: Session, project_id: uuid.UUID) -> dict[str, int]:
    document_count = db.scalar(select(func.count(Document.id)).where(Document.project_id == project_id)) or 0
    job_count = db.scalar(select(func.count(Job.id)).where(Job.project_id == project_id)) or 0
    return {
        "document_count": int(document_count),
        "job_count": int(job_count),
    }

