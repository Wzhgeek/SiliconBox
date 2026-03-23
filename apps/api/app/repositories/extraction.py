import uuid

from sqlalchemy import delete
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.extraction import Entity
from app.models.extraction import Relationship
from app.models.timeline import TimelineEvent


def clear_project_extraction_data(db: Session, project_id: uuid.UUID) -> None:
    db.execute(delete(TimelineEvent).where(TimelineEvent.project_id == project_id, TimelineEvent.run_id.is_(None)))
    db.execute(delete(Relationship).where(Relationship.project_id == project_id))
    db.execute(delete(Entity).where(Entity.project_id == project_id))
    db.commit()


def create_entities(db: Session, entities: list[Entity]) -> list[Entity]:
    db.add_all(entities)
    db.commit()
    for item in entities:
        db.refresh(item)
    return entities


def create_relationships(db: Session, relationships: list[Relationship]) -> list[Relationship]:
    db.add_all(relationships)
    db.commit()
    for item in relationships:
        db.refresh(item)
    return relationships


def list_entities(db: Session, project_id: uuid.UUID, entity_type: str | None = None) -> list[Entity]:
    stmt = select(Entity).where(Entity.project_id == project_id).order_by(Entity.created_at.asc(), Entity.name.asc())
    if entity_type:
        stmt = stmt.where(Entity.entity_type == entity_type)
    return list(db.scalars(stmt).all())


def list_relationships(db: Session, project_id: uuid.UUID) -> list[Relationship]:
    stmt = (
        select(Relationship)
        .where(Relationship.project_id == project_id)
        .order_by(Relationship.created_at.asc())
    )
    return list(db.scalars(stmt).all())


def create_timeline_events(db: Session, timeline_events: list[TimelineEvent]) -> list[TimelineEvent]:
    db.add_all(timeline_events)
    db.commit()
    for item in timeline_events:
        db.refresh(item)
    return timeline_events


def list_timeline_events(db: Session, project_id: uuid.UUID) -> list[TimelineEvent]:
    stmt = (
        select(TimelineEvent)
        .where(TimelineEvent.project_id == project_id)
        .order_by(TimelineEvent.created_at.asc(), TimelineEvent.event_code.asc())
    )
    return list(db.scalars(stmt).all())
