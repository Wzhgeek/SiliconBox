from __future__ import annotations

import sys
import uuid
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.models.extraction import Entity
from app.models.extraction import Relationship
from app.services.graph_dedup import entity_dedup_key
from app.services.graph_dedup import relationship_dedup_key


def compact_project(project_id: uuid.UUID) -> tuple[int, int]:
    db = SessionLocal()
    merged_entities = 0
    merged_relationships = 0
    try:
        entities = list(
            db.scalars(
                select(Entity)
                .where(Entity.project_id == project_id)
                .order_by(Entity.updated_at.desc(), Entity.created_at.desc(), Entity.id.desc())
            ).all()
        )
        canonical_by_key: dict[str, Entity] = {}
        entity_id_remap: dict[uuid.UUID, uuid.UUID] = {}
        for item in entities:
            item.dedup_key = entity_dedup_key(
                entity_type=item.entity_type,
                name=item.name,
                summary=item.summary,
                entity_code=item.entity_code,
            )
            canonical = canonical_by_key.get(item.dedup_key)
            if canonical is None:
                canonical_by_key[item.dedup_key] = item
                continue
            entity_id_remap[item.id] = canonical.id
            merged_entities += 1
            db.delete(item)

        if entity_id_remap:
            relationships = list(db.scalars(select(Relationship).where(Relationship.project_id == project_id)).all())
            for rel in relationships:
                if rel.from_entity_id in entity_id_remap:
                    rel.from_entity_id = entity_id_remap[rel.from_entity_id]
                if rel.to_entity_id in entity_id_remap:
                    rel.to_entity_id = entity_id_remap[rel.to_entity_id]
                rel.dedup_key = relationship_dedup_key(
                    from_entity_id=str(rel.from_entity_id),
                    to_entity_id=str(rel.to_entity_id),
                    relation_type=rel.relation_type,
                    directionality=rel.directionality,
                )

        relationships = list(
            db.scalars(
                select(Relationship)
                .where(Relationship.project_id == project_id)
                .order_by(Relationship.updated_at.desc(), Relationship.created_at.desc(), Relationship.id.desc())
            ).all()
        )
        rel_canonical_by_key: dict[str, Relationship] = {}
        for rel in relationships:
            rel.dedup_key = relationship_dedup_key(
                from_entity_id=str(rel.from_entity_id),
                to_entity_id=str(rel.to_entity_id),
                relation_type=rel.relation_type,
                directionality=rel.directionality,
            )
            canonical = rel_canonical_by_key.get(rel.dedup_key)
            if canonical is None:
                rel_canonical_by_key[rel.dedup_key] = rel
                continue
            merged_relationships += 1
            db.delete(rel)

        db.commit()
        return merged_entities, merged_relationships
    finally:
        db.close()


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("usage: compact_graph_duplicates.py <project_id>")
    project_id = uuid.UUID(sys.argv[1])
    merged_entities, merged_relationships = compact_project(project_id)
    print(
        f"project={project_id} merged_entities={merged_entities} "
        f"merged_relationships={merged_relationships}"
    )


if __name__ == "__main__":
    main()
