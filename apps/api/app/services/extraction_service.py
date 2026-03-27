import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.extractors.base import BaseExtractor
from app.extractors.llm import LLMExtractor
from app.extractors.rule import RuleExtractor
from app.models.extraction import Entity
from app.models.extraction import Relationship
from app.models.timeline import TimelineEvent
from app.repositories.extraction import clear_project_extraction_data
from app.repositories.extraction import create_entities
from app.repositories.extraction import create_relationships
from app.repositories.extraction import create_timeline_events
from app.repositories.project import create_job
from app.repositories.project import get_project
from app.repositories.project import list_documents
from app.services.graph_service import GraphService


class ExtractionService:
    def __init__(self, db: Session):
        self.db = db

    def run(
        self,
        *,
        project_id: uuid.UUID,
        document_ids: list[uuid.UUID] | None,
        provider: str | None,
        mode: str | None = None,
    ) -> dict:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

        documents = list_documents(self.db, project_id)
        if document_ids:
            document_ids_set = set(document_ids)
            documents = [item for item in documents if item.id in document_ids_set]
        if not documents:
            raise ValueError("no documents available for extraction")

        extractor = self._get_extractor(provider or settings.extraction_provider, project_id=project_id, mode=mode)
        result = extractor.extract(
            scenario_type=project.scenario_type,
            documents=[
                {
                    "id": str(doc.id),
                    "name": doc.name,
                    "content_text": doc.content_text,
                    "file_type": doc.file_type,
                }
                for doc in documents
            ],
        )
        extraction_source_method = str((result.get("meta") or {}).get("source_method") or extractor.provider_name)

        clear_project_extraction_data(self.db, project_id)
        source_document_ids = [str(item.id) for item in documents]
        entity_rows: list[Entity] = []
        entity_id_by_name: dict[str, uuid.UUID] = {}

        for index, item in enumerate(result["entities"], start=1):
            # 按 name 去重：同名实体只保留第一个
            if item["name"] in entity_id_by_name:
                continue
            entity_id = uuid.uuid4()
            entity_code = f"{item['entity_type']}_{index:03d}"
            entity = Entity(
                id=entity_id,
                project_id=project.id,
                entity_code=entity_code,
                entity_type=item["entity_type"],
                name=item["name"],
                summary=item.get("summary"),
                description=item.get("description"),
                attrs_json={**(item.get("attrs_json") or {}), "source_method": extraction_source_method},
                confidence_score=item.get("confidence_score"),
                source_document_ids=source_document_ids,
            )
            entity_rows.append(entity)
            entity_id_by_name[item["name"]] = entity_id

        create_entities(self.db, entity_rows)

        relationship_rows: list[Relationship] = []
        for index, item in enumerate(result["relationships"], start=1):
            from_entity_id = entity_id_by_name.get(item["from_name"])
            to_entity_id = entity_id_by_name.get(item["to_name"])
            if not from_entity_id or not to_entity_id:
                continue
            relationship_rows.append(
                Relationship(
                    id=uuid.uuid4(),
                    project_id=project.id,
                    relation_code=f"rel_{index:03d}",
                    from_entity_id=from_entity_id,
                    to_entity_id=to_entity_id,
                    relation_type=item["relation_type"],
                    directionality="directed",
                    weight=item.get("weight"),
                    confidence_score=item.get("confidence_score"),
                    attrs_json={**(item.get("attrs_json") or {}), "source_method": extraction_source_method},
                    source_document_ids=source_document_ids,
                )
            )
        if relationship_rows:
            create_relationships(self.db, relationship_rows)

        timeline_rows: list[TimelineEvent] = []
        for index, item in enumerate(result.get("timeline_events", []), start=1):
            related_entity_ids = [
                str(entity_id_by_name[name])
                for name in item.get("related_entity_names", [])
                if name in entity_id_by_name
            ]
            timeline_rows.append(
                TimelineEvent(
                    id=uuid.uuid4(),
                    project_id=project.id,
                    event_code=f"timeline_{index:03d}",
                    event_type=item["event_type"],
                    title=item["title"],
                    description=item.get("description"),
                    happened_at_label=item.get("happened_at_label"),
                    importance_score=item.get("importance_score"),
                    related_entity_ids=related_entity_ids,
                    payload_json=item.get("payload_json") or {"source_method": extractor.provider_name},
                )
            )
        if timeline_rows:
            create_timeline_events(self.db, timeline_rows)

        job = create_job(
            self.db,
            project_id=project.id,
            job_type="extract",
            status="success",
            progress=100,
            request_json={
                "provider": extractor.provider_name,
                "mode": mode or "balanced",
                "source_method": extraction_source_method,
                "document_ids": source_document_ids,
            },
            result_json={
                "entity_count": len(entity_rows),
                "relationship_count": len(relationship_rows),
                "timeline_event_count": len(timeline_rows),
                "source_method": extraction_source_method,
            },
        )
        try:
            GraphService(self.db).sync_project_graph(project.id)
        except Exception:
            pass
        return {
            "job_id": job.id,
            "status": job.status,
            "provider": extractor.provider_name,
            "mode": mode or "balanced",
            "source_method": extraction_source_method,
            "entity_count": len(entity_rows),
            "relationship_count": len(relationship_rows),
            "timeline_event_count": len(timeline_rows),
        }

    def _get_extractor(self, provider: str, *, project_id: uuid.UUID, mode: str | None) -> BaseExtractor:
        if provider == "rule":
            return RuleExtractor()
        if provider == "llm":
            return LLMExtractor(project_id=project_id, mode=mode)
        raise ValueError(f"unsupported extraction provider: {provider}")
