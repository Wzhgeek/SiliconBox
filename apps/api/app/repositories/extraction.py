import uuid

from sqlalchemy import delete
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.extraction import Entity
from app.models.extraction import Relationship
from app.models.timeline import TimelineEvent
from app.services.graph_dedup import entity_dedup_key
from app.services.graph_dedup import relationship_dedup_key


def clear_project_extraction_data(db: Session, project_id: uuid.UUID) -> None:
    db.execute(delete(TimelineEvent).where(TimelineEvent.project_id == project_id, TimelineEvent.run_id.is_(None)))
    db.execute(delete(Relationship).where(Relationship.project_id == project_id))
    db.execute(delete(Entity).where(Entity.project_id == project_id))
    db.commit()


def create_entities(db: Session, entities: list[Entity]) -> list[Entity]:
    created: list[Entity] = []
    for entity in entities:
        created.append(create_entity(db, entity, commit=False))
    db.commit()
    for item in created:
        db.refresh(item)
    return created


def create_entity(db: Session, entity: Entity, commit: bool = True) -> Entity:
    entity.dedup_key = entity_dedup_key(
        entity_type=entity.entity_type,
        name=entity.name,
        summary=entity.summary,
        entity_code=entity.entity_code,
    )
    existing = db.scalar(
        select(Entity).where(
            Entity.project_id == entity.project_id,
            Entity.dedup_key == entity.dedup_key,
        )
    )
    if existing is not None:
        existing.summary = entity.summary or existing.summary
        existing.description = entity.description or existing.description
        existing.confidence_score = entity.confidence_score if entity.confidence_score is not None else existing.confidence_score
        existing.source_document_ids = list(
            {
                *list(existing.source_document_ids or []),
                *list(entity.source_document_ids or []),
            }
        )
        existing.attrs_json = {
            **(existing.attrs_json or {}),
            **(entity.attrs_json or {}),
        }
        db.add(existing)
        if commit:
            db.commit()
            db.refresh(existing)
        else:
            db.flush()
        return existing
    db.add(entity)
    if commit:
        db.commit()
        db.refresh(entity)
    else:
        db.flush()
    return entity


def create_relationships(db: Session, relationships: list[Relationship]) -> list[Relationship]:
    created: list[Relationship] = []
    for relationship in relationships:
        created.append(create_relationship(db, relationship, commit=False))
    db.commit()
    for item in created:
        db.refresh(item)
    return created


def create_relationship(db: Session, relationship: Relationship, commit: bool = True) -> Relationship:
    relationship.dedup_key = relationship_dedup_key(
        from_entity_id=str(relationship.from_entity_id),
        to_entity_id=str(relationship.to_entity_id),
        relation_type=relationship.relation_type,
        directionality=relationship.directionality,
    )
    existing = db.scalar(
        select(Relationship).where(
            Relationship.project_id == relationship.project_id,
            Relationship.dedup_key == relationship.dedup_key,
        )
    )
    if existing is not None:
        existing.weight = relationship.weight if relationship.weight is not None else existing.weight
        existing.confidence_score = (
            relationship.confidence_score if relationship.confidence_score is not None else existing.confidence_score
        )
        existing.source_document_ids = list(
            {
                *list(existing.source_document_ids or []),
                *list(relationship.source_document_ids or []),
            }
        )
        existing.attrs_json = {
            **(existing.attrs_json or {}),
            **(relationship.attrs_json or {}),
        }
        db.add(existing)
        if commit:
            db.commit()
            db.refresh(existing)
        else:
            db.flush()
        return existing
    db.add(relationship)
    if commit:
        db.commit()
        db.refresh(relationship)
    else:
        db.flush()
    return relationship


def get_entity(db: Session, project_id: uuid.UUID, entity_id: uuid.UUID) -> Entity | None:
    stmt = select(Entity).where(Entity.project_id == project_id, Entity.id == entity_id)
    return db.scalar(stmt)


def get_relationship(db: Session, project_id: uuid.UUID, relationship_id: uuid.UUID) -> Relationship | None:
    stmt = select(Relationship).where(Relationship.project_id == project_id, Relationship.id == relationship_id)
    return db.scalar(stmt)


def update_entity(db: Session, entity: Entity) -> Entity:
    entity.dedup_key = entity_dedup_key(
        entity_type=entity.entity_type,
        name=entity.name,
        summary=entity.summary,
        entity_code=entity.entity_code,
    )
    db.add(entity)
    db.commit()
    db.refresh(entity)
    return entity


def update_relationship(db: Session, relationship: Relationship) -> Relationship:
    relationship.dedup_key = relationship_dedup_key(
        from_entity_id=str(relationship.from_entity_id),
        to_entity_id=str(relationship.to_entity_id),
        relation_type=relationship.relation_type,
        directionality=relationship.directionality,
    )
    db.add(relationship)
    db.commit()
    db.refresh(relationship)
    return relationship


def delete_entity(db: Session, entity: Entity) -> None:
    db.delete(entity)
    db.commit()


def delete_relationship(db: Session, relationship: Relationship) -> None:
    db.delete(relationship)
    db.commit()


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
