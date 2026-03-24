import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.report import Report


def create_report(
    db: Session,
    *,
    project_id: uuid.UUID,
    run_id: uuid.UUID | None,
    branch_id: uuid.UUID | None,
    report_type: str,
    title: str,
    status: str,
    report_json: dict,
    markdown_content: str | None,
) -> Report:
    item = Report(
        id=uuid.uuid4(),
        project_id=project_id,
        run_id=run_id,
        branch_id=branch_id,
        report_type=report_type,
        title=title,
        status=status,
        report_json=report_json,
        markdown_content=markdown_content,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def list_reports(db: Session, project_id: uuid.UUID) -> list[Report]:
    stmt = (
        select(Report)
        .where(Report.project_id == project_id)
        .order_by(Report.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_report(db: Session, project_id: uuid.UUID, report_id: uuid.UUID) -> Report | None:
    stmt = select(Report).where(Report.project_id == project_id, Report.id == report_id)
    return db.scalar(stmt)
