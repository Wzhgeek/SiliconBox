import logging
import uuid
from collections.abc import Callable
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from datetime import timezone
from typing import Any

from sqlalchemy.orm import Session

from app.extractors.llm import LLMExtractor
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
from app.repositories.project import update_job_status
from app.services.cancellation import is_cancelled
from app.services.cancellation import register_operation
from app.services.cancellation import unregister_operation
from app.services.graph_service import GraphService

logger = logging.getLogger(__name__)

# 与 sql/silicon-sandbox-postgres-init-v1.0.sql 中 CHECK 一致
_DB_ENTITY_TYPES = frozenset({"person", "org", "place", "event", "evidence", "resource"})
_DB_RELATION_TYPES = frozenset(
    {
        "knows",
        "supports",
        "opposes",
        "participates_in",
        "located_at",
        "caused_by",
        "owns",
        "suggests",
        "conflicts_with",
    },
)


def _normalize_entity_type_for_db(raw: object) -> str:
    """LLM 常返回 Person/Evidence 等，库要求小写枚举。"""
    s = str(raw or "").strip().lower().replace(" ", "_").replace("-", "_")
    if s in _DB_ENTITY_TYPES:
        return s
    aliases = {
        "human": "person",
        "people": "person",
        "individual": "person",
        "student": "person",
        "teacher": "person",
        "faculty": "person",
        "staff": "person",
        "witness": "person",
        "suspect": "person",
        "perpetrator": "person",
        "victim": "person",
        "organization": "org",
        "organisation": "org",
        "company": "org",
        "institution": "org",
        "school": "org",
        "university": "org",
        "department": "org",
        "location": "place",
        "address": "place",
        "venue": "place",
        "building": "place",
        "area": "place",
        "incident": "event",
        "meeting": "event",
        "clue": "evidence",
        "proof": "evidence",
        "proof_item": "evidence",
        "material": "evidence",
        "vehicle": "evidence",
        "car": "evidence",
        "weapon": "evidence",
        "document": "resource",
        "file": "resource",
        "object": "resource",
        "device": "resource",
        "tool": "resource",
    }
    if s in aliases:
        return aliases[s]
    return "person"


def _normalize_relation_type_for_db(raw: object) -> str:
    """关系类型必须为库内 9 种之一；未知则降级为 knows。"""
    s = str(raw or "").strip().lower().replace(" ", "_").replace("-", "_")
    if s in _DB_RELATION_TYPES:
        return s
    aliases = {
        "related_to": "knows",
        "related": "knows",
        "association": "knows",
        "colleague": "knows",
        "friend": "knows",
        "family": "knows",
        "mentor": "knows",
        "advisor": "knows",
        "supervisor": "knows",
        "employed_by": "participates_in",
        "works_for": "participates_in",
        "member_of": "participates_in",
        "located_in": "located_at",
        "at": "located_at",
        "based_in": "located_at",
        "results_in": "caused_by",
        "leads_to": "caused_by",
        "dispute": "conflicts_with",
        "argued": "conflicts_with",
        "against": "opposes",
        "help": "supports",
        "assist": "supports",
    }
    if s in aliases:
        return aliases[s]
    raw_s = str(raw or "")
    if any(k in raw_s for k in ("冲突", "反对", "争执")):
        return "conflicts_with"
    if any(k in raw_s for k in ("位于", "地点", "在", "现场")):
        return "located_at"
    if any(k in raw_s for k in ("导致", "引起", "因果")):
        return "caused_by"
    if any(k in raw_s for k in ("拥有", "持有", "所属")):
        return "owns"
    if any(k in raw_s for k in ("参与", "参加", "出席")):
        return "participates_in"
    if any(k in raw_s for k in ("支持", "赞成")):
        return "supports"
    if any(k in raw_s for k in ("反对", "抵制")):
        return "opposes"
    return "knows"


def _preview_graph_data(entities: list[dict], relationships: list[dict]) -> dict[str, Any]:
    """流式预览：与前端 GraphData 对齐，节点 id 为确定性 UUID5（非库内真实 id）。"""
    name_to_id: dict[str, str] = {}
    nodes: list[dict[str, Any]] = []
    for e in entities:
        name = (e.get("name") or "").strip()
        if not name:
            continue
        et = _normalize_entity_type_for_db(e.get("entity_type"))
        nid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"extract-stream:{name}"))
        name_to_id[name] = nid
        nodes.append(
            {
                "id": nid,
                "label": name,
                "type": et,
                "attrs": {**(e.get("attrs_json") or {}), "extract_preview": True},
            },
        )
    edges: list[dict[str, Any]] = []
    for i, r in enumerate(relationships):
        fn = (r.get("from_name") or "").strip()
        tn = (r.get("to_name") or "").strip()
        if fn not in name_to_id or tn not in name_to_id:
            continue
        rt = _normalize_relation_type_for_db(r.get("relation_type"))
        eid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"extract-stream-edge:{fn}:{tn}:{rt}:{i}"))
        edges.append(
            {
                "id": eid,
                "source": name_to_id[fn],
                "target": name_to_id[tn],
                "type": rt,
                "weight": r.get("weight"),
                "attrs": {**(r.get("attrs_json") or {}), "extract_preview": True},
            },
        )
    return {
        "nodes": nodes,
        "edges": edges,
        "stats": {"node_count": len(nodes), "edge_count": len(edges)},
        "metadata": {"extract_preview": True},
    }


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
        max_entities: int = 20,
        max_relationships: int = 20,
        max_timeline_events: int = 20,
        is_cancelled_cb: Callable[[], bool] | None = None,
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
        extractable_documents = self._documents_with_content(documents)
        if not extractable_documents:
            raise ValueError(self._build_no_content_error(documents))

        extractor = LLMExtractor(project_id=project_id, mode=mode)

        job = create_job(
            self.db,
            project_id=project.id,
            job_type="extract",
            status="running",
            request_json={
                "document_ids": [str(d.id) for d in extractable_documents],
                "provider": extractor.provider_name,
                "mode": mode or "balanced",
                "max_entities": max_entities,
                "max_relationships": max_relationships,
                "max_timeline_events": max_timeline_events,
            },
            started_at=datetime.now(timezone.utc),
        )

        pid = str(project_id)
        register_operation(pid)
        try:
            result = extractor.extract(
                scenario_type=project.scenario_type,
                documents=[
                    {
                        "id": str(doc.id),
                        "name": doc.name,
                        "content_text": doc.content_text,
                        "file_type": doc.file_type,
                    }
                    for doc in extractable_documents
                ],
                max_entities=max_entities,
                max_relationships=max_relationships,
                max_timeline_events=max_timeline_events,
                is_cancelled_cb=is_cancelled_cb,
            )
        except Exception:
            update_job_status(
                self.db,
                job_id=job.id,
                status="failed",
                finished_at=datetime.now(timezone.utc),
            )
            raise
        finally:
            unregister_operation(pid)

        return self._persist_extraction_output(
            project=project,
            documents=extractable_documents,
            result=result,
            extractor=extractor,
            mode=mode,
            max_entities=max_entities,
            max_relationships=max_relationships,
            max_timeline_events=max_timeline_events,
            job=job,
        )

    def _persist_extraction_output(
        self,
        *,
        project,
        documents: list,
        result: dict,
        extractor: LLMExtractor,
        mode: str | None,
        max_entities: int,
        max_relationships: int,
        max_timeline_events: int,
        job=None,
        cancelled: bool = False,
    ) -> dict:
        extraction_source_method = str((result.get("meta") or {}).get("source_method") or extractor.provider_name)
        project_id = project.id
        clear_project_extraction_data(self.db, project_id)
        source_document_ids = [str(item.id) for item in documents]
        entity_rows: list[Entity] = []
        entity_id_by_name: dict[str, uuid.UUID] = {}

        for index, item in enumerate(result["entities"], start=1):
            entity_id = uuid.uuid4()
            et_norm = _normalize_entity_type_for_db(item.get("entity_type"))
            entity_code = f"{et_norm}_{index:03d}"
            entity = Entity(
                id=entity_id,
                project_id=project.id,
                entity_code=entity_code,
                entity_type=et_norm,
                name=item["name"],
                summary=item.get("summary"),
                description=item.get("description"),
                attrs_json={**(item.get("attrs_json") or {}), "source_method": extraction_source_method},
                confidence_score=item.get("confidence_score"),
                source_document_ids=source_document_ids,
            )
            entity_rows.append(entity)
            entity_id_by_name[item["name"]] = entity_id

        persisted_entities = create_entities(self.db, entity_rows)
        for item, persisted in zip(result["entities"], persisted_entities, strict=False):
            entity_id_by_name[item["name"]] = persisted.id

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
                    relation_type=_normalize_relation_type_for_db(item.get("relation_type")),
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
            llm_et = item.get("event_type")
            t_payload = dict(item.get("payload_json") or {})
            t_payload.setdefault("source_method", extractor.provider_name)
            if llm_et and str(llm_et).strip() and str(llm_et).strip() != "extracted":
                t_payload["llm_event_type"] = llm_et
            timeline_rows.append(
                TimelineEvent(
                    id=uuid.uuid4(),
                    project_id=project.id,
                    event_code=f"timeline_{index:03d}",
                    event_type="extracted",
                    title=item["title"],
                    description=item.get("description"),
                    happened_at_label=item.get("happened_at_label"),
                    importance_score=item.get("importance_score"),
                    related_entity_ids=related_entity_ids,
                    payload_json=t_payload,
                )
            )
        if timeline_rows:
            create_timeline_events(self.db, timeline_rows)

        job_status = "cancelled" if cancelled else "success"
        if job is None:
            job = create_job(
                self.db,
                project_id=project.id,
                job_type="extract",
                status=job_status,
                progress=100 if not cancelled else int(len(entity_rows) / max(max_entities, 1) * 100),
                request_json={
                    "provider": extractor.provider_name,
                    "mode": mode or "balanced",
                    "source_method": extraction_source_method,
                    "document_ids": source_document_ids,
                    "max_entities": max_entities,
                    "max_relationships": max_relationships,
                    "max_timeline_events": max_timeline_events,
                },
                result_json={
                    "entity_count": len(entity_rows),
                    "relationship_count": len(relationship_rows),
                    "timeline_event_count": len(timeline_rows),
                    "source_method": extraction_source_method,
                },
                finished_at=datetime.now(timezone.utc) if cancelled else None,
            )
        else:
            job.status = job_status
            job.finished_at = datetime.now(timezone.utc)
            job.result_json = {
                "entity_count": len(entity_rows),
                "relationship_count": len(relationship_rows),
                "timeline_event_count": len(timeline_rows),
                "source_method": extraction_source_method,
            }
        try:
            GraphService(self.db).sync_project_graph(project.id)
        except Exception:
            logger.warning("Failed to sync project graph for project_id=%s", project.id)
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

    def iter_extract_stream(
        self,
        *,
        project_id: uuid.UUID,
        document_ids: list[uuid.UUID] | None,
        provider: str | None,
        mode: str | None = None,
        max_entities: int = 20,
        max_relationships: int = 20,
        max_timeline_events: int = 20,
        is_cancelled_cb: Callable[[], bool] | None = None,
    ) -> Iterator[dict[str, Any]]:
        """按 LLM batch 顺序产出逐节点/逐边 SSE 事件，最后持久化并产出 done。"""
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

        documents = list_documents(self.db, project_id)
        if document_ids:
            document_ids_set = set(document_ids)
            documents = [item for item in documents if item.id in document_ids_set]
        if not documents:
            raise ValueError("no documents available for extraction")
        extractable_documents = self._documents_with_content(documents)
        if not extractable_documents:
            raise ValueError(self._build_no_content_error(documents))

        doc_payloads = [
            {
                "id": str(doc.id),
                "name": doc.name,
                "content_text": doc.content_text,
                "file_type": doc.file_type,
            }
            for doc in extractable_documents
        ]
        extractor = LLMExtractor(project_id=project_id, mode=mode)
        prepared = extractor._prepare_documents(doc_payloads)
        if not prepared:
            raise ValueError("no documents available for extraction")

        stream_job = create_job(
            self.db,
            project_id=project.id,
            job_type="extract",
            status="running",
            request_json={
                "document_ids": [str(d.id) for d in extractable_documents],
                "provider": extractor.provider_name,
                "mode": mode or "balanced",
                "stream": True,
                "max_entities": max_entities,
                "max_relationships": max_relationships,
                "max_timeline_events": max_timeline_events,
            },
            started_at=datetime.now(timezone.utc),
        )

        executor = ThreadPoolExecutor(max_workers=2)
        fut_tl = None
        if int(max_timeline_events) > 0:
            fut_tl = executor.submit(
                extractor.extract_timeline_standalone,
                project.scenario_type,
                prepared,
                int(max_timeline_events),
            )

        partial_results: list[dict] = []
        prev_entity_names: set[str] = set()
        prev_edge_keys: set[tuple[str, str, str]] = set()
        stream_cancelled = False
        try:
            batches = extractor._build_batches(prepared)
            n = max(len(batches), 1)
            batch_max_e = max(1, (int(max_entities) + n - 1) // n)
            batch_max_r = max(1, (int(max_relationships) + n - 1) // n)
            for batch in batches:
                # Check cancellation before processing the next batch
                if is_cancelled_cb is not None and is_cancelled_cb():
                    stream_cancelled = True
                    break
                one = extractor._extract_single_batch_graph_only(
                    scenario_type=project.scenario_type,
                    batch=batch,
                    batch_max_entities=batch_max_e,
                    batch_max_relationships=batch_max_r,
                )
                partial_results.append(one)
                total_batches = len(partial_results)
                merged = extractor._merge_partial_results(partial_results)
                capped = extractor._apply_hard_limits(
                    merged,
                    max_entities=int(max_entities),
                    max_relationships=int(max_relationships),
                    max_timeline_events=0,
                )

                # Build name-to-id mapping for all current entities
                name_to_id: dict[str, str] = {}
                for e in capped["entities"]:
                    name = (e.get("name") or "").strip()
                    if name:
                        nid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"extract-stream:{name}"))
                        name_to_id[name] = nid

                # Yield new nodes (delta from previous batches)
                nodes_added = 0
                for e in capped["entities"]:
                    name = (e.get("name") or "").strip()
                    if not name or name in prev_entity_names:
                        continue
                    node = self._single_preview_node(e)
                    if not node:
                        continue
                    yield {"type": "node_added", "node": node}
                    nodes_added += 1
                    prev_entity_names.add(name)

                # Yield new edges (delta from previous batches)
                edges_added = 0
                for r in capped["relationships"]:
                    fn = (r.get("from_name") or "").strip()
                    tn = (r.get("to_name") or "").strip()
                    if not fn or not tn:
                        continue
                    if fn not in name_to_id or tn not in name_to_id:
                        continue
                    rt = _normalize_relation_type_for_db(r.get("relation_type"))
                    edge_key = (fn, tn, rt)
                    if edge_key in prev_edge_keys:
                        continue
                    source_id = name_to_id[fn]
                    target_id = name_to_id[tn]
                    edge = self._single_preview_edge(r, source_id, target_id)
                    if not edge:
                        continue
                    yield {"type": "edge_added", "edge": edge}
                    edges_added += 1
                    prev_edge_keys.add(edge_key)

                yield {
                    "type": "batch_complete",
                    "batch_index": total_batches,
                    "total_batches": n,
                    "nodes_added": nodes_added,
                    "edges_added": edges_added,
                }

            timeline_events: list = []
            if fut_tl is not None:
                try:
                    timeline_events = list(fut_tl.result().get("timeline_events") or [])
                except Exception:
                    timeline_events = []

            merged = extractor._merge_partial_results(partial_results)
            merged["timeline_events"] = timeline_events
            capped_last = extractor._apply_hard_limits(
                merged,
                max_entities=int(max_entities),
                max_relationships=int(max_relationships),
                max_timeline_events=int(max_timeline_events),
            )
            result = extractor._package_for_persist(capped_last, batch_count=len(batches))
        finally:
            executor.shutdown(wait=False)

        # Cancel the timeline future if stream was cancelled
        if stream_cancelled and fut_tl is not None:
            fut_tl.cancel()

        if stream_cancelled:
            # Persist partial extraction results (whatever batches completed)
            done = self._persist_extraction_output(
                project=project,
                documents=extractable_documents,
                result=result if not stream_cancelled else extractor._package_for_persist(
                    extractor._apply_hard_limits(
                        extractor._merge_partial_results(partial_results),
                        max_entities=int(max_entities),
                        max_relationships=int(max_relationships),
                        max_timeline_events=0,
                    ),
                    batch_count=len(partial_results),
                ),
                extractor=extractor,
                mode=mode,
                max_entities=max_entities,
                max_relationships=max_relationships,
                max_timeline_events=max_timeline_events,
                job=stream_job,
                cancelled=True,
            )
            yield {
                "type": "cancelled",
                "job_id": str(done["job_id"]),
                "entity_count": done["entity_count"],
                "relationship_count": done["relationship_count"],
            }
        else:
            done = self._persist_extraction_output(
                project=project,
                documents=extractable_documents,
                result=result,
                extractor=extractor,
                mode=mode,
                max_entities=max_entities,
                max_relationships=max_relationships,
                max_timeline_events=max_timeline_events,
                job=stream_job,
            )
            yield {
                "type": "done",
                "job_id": str(done["job_id"]),
                "status": done["status"],
                "provider": done["provider"],
                "entity_count": done["entity_count"],
                "relationship_count": done["relationship_count"],
                "timeline_event_count": done["timeline_event_count"],
            }

    @staticmethod
    def _single_preview_node(node: dict) -> dict[str, Any]:
        """将实体 dict 转换为预览节点 dict（id/label/type/attrs）。"""
        name = (node.get("name") or "").strip()
        if not name:
            return {}
        et = _normalize_entity_type_for_db(node.get("entity_type"))
        nid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"extract-stream:{name}"))
        return {
            "id": nid,
            "label": name,
            "type": et,
            "attrs": {**(node.get("attrs_json") or {}), "extract_preview": True},
        }

    @staticmethod
    def _single_preview_edge(edge: dict, source_id: str, target_id: str) -> dict[str, Any]:
        """将关系 dict 转换为预览边 dict（id/source/target/type/weight/attrs）。"""
        rt = _normalize_relation_type_for_db(edge.get("relation_type"))
        eid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"extract-stream-edge:{source_id}:{target_id}:{rt}"))
        return {
            "id": eid,
            "source": source_id,
            "target": target_id,
            "type": rt,
            "weight": edge.get("weight"),
            "attrs": {**(edge.get("attrs_json") or {}), "extract_preview": True},
        }

    @staticmethod
    def _documents_with_content(documents: list) -> list:
        return [doc for doc in documents if str(getattr(doc, "content_text", "") or "").strip()]

    @staticmethod
    def _build_no_content_error(documents: list) -> str:
        failed = 0
        pending = 0
        success_empty = 0
        samples: list[str] = []
        for item in documents[:4]:
            status = str(getattr(item, "parse_status", "") or "unknown")
            error = str(getattr(item, "parse_error", "") or "").strip()
            name = str(getattr(item, "name", "") or "document")
            if status == "failed":
                failed += 1
            elif status in {"pending", "running"}:
                pending += 1
            else:
                success_empty += 1
            detail = f"{name}(status={status}"
            if error:
                detail += f",error={error[:80]}"
            detail += ")"
            samples.append(detail)
        return (
            "no parsed document content available for extraction; "
            f"failed={failed}, pending_or_running={pending}, success_but_empty={success_empty}; "
            f"samples=[{'; '.join(samples)}]"
        )
