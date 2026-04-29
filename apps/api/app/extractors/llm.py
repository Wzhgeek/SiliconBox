from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed

from app.agents.contracts import GraphOnlyExtractionOutput
from app.agents.contracts import TimelineOnlyExtractionOutput
from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_graph_only_extraction_prompt
from app.agents.prompts import build_timeline_extraction_prompt
from app.core.config import settings
from app.extractors.base import BaseExtractor


class LLMExtractor(BaseExtractor):
    provider_name = "llm"

    def __init__(self, *, project_id=None, mode: str | None = None):
        self.project_id = project_id
        self.mode = mode

    def extract(
        self,
        *,
        scenario_type: str,
        documents: list[dict],
        max_entities: int = 20,
        max_relationships: int = 20,
        max_timeline_events: int = 20,
        is_cancelled_cb: Callable[[], bool] | None = None,
    ) -> dict:
        prepared_docs = self._prepare_documents(documents)
        batches = self._build_batches(prepared_docs)
        n = max(len(batches), 1)
        batch_max_e = max(1, (int(max_entities) + n - 1) // n)
        batch_max_r = max(1, (int(max_relationships) + n - 1) // n)

        max_workers = min(max(len(batches), 1) + (1 if int(max_timeline_events) > 0 else 0), 8)
        partial_results: list[dict] = [None] * len(batches)  # type: ignore[list-item]
        timeline_payload: dict = {"timeline_events": [], "meta": {}}
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            fut_tl = None
            if int(max_timeline_events) > 0:
                fut_tl = executor.submit(
                    self.extract_timeline_standalone,
                    scenario_type,
                    prepared_docs,
                    int(max_timeline_events),
                )
            fut_map = {
                executor.submit(
                    self._extract_single_batch_graph_only,
                    scenario_type=scenario_type,
                    batch=batch,
                    batch_max_entities=batch_max_e,
                    batch_max_relationships=batch_max_r,
                ): idx
                for idx, batch in enumerate(batches)
            }
            cancelled = False
            for future in as_completed(fut_map):
                if not cancelled and is_cancelled_cb is not None and is_cancelled_cb():
                    cancelled = True
                    # Cancel remaining futures (best-effort)
                    for f in fut_map:
                        f.cancel()
                idx = fut_map[future]
                if future.cancelled():
                    continue
                try:
                    partial_results[idx] = future.result()
                except Exception:
                    partial_results[idx] = None
            # Also cancel timeline future if extraction was cancelled
            if cancelled and fut_tl is not None:
                fut_tl.cancel()
            merged = self._merge_partial_results([item for item in partial_results if item])
            if fut_tl is not None:
                try:
                    timeline_payload = fut_tl.result()
                except Exception:
                    timeline_payload = {"timeline_events": [], "meta": {}}
            merged["timeline_events"] = list(timeline_payload.get("timeline_events") or [])
        capped = self._apply_hard_limits(
            merged,
            max_entities=int(max_entities),
            max_relationships=int(max_relationships),
            max_timeline_events=int(max_timeline_events),
        )
        return self._package_for_persist(capped, batch_count=len(batches))

    def _package_for_persist(self, capped: dict, *, batch_count: int) -> dict:
        """将截断后的抽取结果包装为与 extract() 相同的持久化结构。"""
        return {
            "entities": [
                {
                    **item,
                    "attrs_json": {
                        **(item.get("attrs_json") or {}),
                        "source_method": "real_llm",
                    },
                }
                for item in capped["entities"]
            ],
            "relationships": [
                {
                    **item,
                    "attrs_json": {
                        **(item.get("attrs_json") or {}),
                        "source_method": "real_llm",
                    },
                }
                for item in capped["relationships"]
            ],
            "timeline_events": [
                {
                    **item,
                    "payload_json": {
                        **(item.get("payload_json") or {}),
                        "source_method": "real_llm",
                        "llm_raw_extraction": {
                            **build_provider_metadata("extract_timeline", project_id=self.project_id, mode=self.mode),
                            "batch_count": batch_count,
                        },
                    },
                }
                for item in capped["timeline_events"]
            ],
            "meta": {
                **(capped.get("meta") or {}),
                "provider": self.provider_name,
                "source_method": "real_llm",
                "batch_count": batch_count,
                "llm_graph": build_provider_metadata("extract_graph", project_id=self.project_id, mode=self.mode),
                "llm_timeline": build_provider_metadata("extract_timeline", project_id=self.project_id, mode=self.mode),
            },
        }

    def extract_timeline_standalone(
        self,
        scenario_type: str,
        prepared_documents: list[dict],
        max_timeline_events: int,
    ) -> dict:
        """独立时间线子任务（可与图谱 batch 并行；单独 task 路由与模型）。"""
        if int(max_timeline_events) <= 0:
            return {"timeline_events": [], "meta": {}}
        llm_result = invoke_structured_json_with_raw(
            TimelineOnlyExtractionOutput,
            build_timeline_extraction_prompt(
                scenario_type,
                prepared_documents,
                max_timeline_events=int(max_timeline_events),
            ),
            task="extract_timeline",
            project_id=self.project_id,
            mode=self.mode,
        )
        parsed = llm_result.parsed
        return {
            "timeline_events": [item.model_dump() for item in parsed.timeline_events],
            "meta": {
                **(parsed.meta or {}),
                "raw_content": llm_result.raw_content,
                "raw_json_text": llm_result.raw_json_text,
            },
        }

    def extract_streaming_batches(
        self,
        *,
        scenario_type: str,
        documents: list[dict] | None = None,
        prepared_documents: list[dict] | None = None,
        max_entities: int = 20,
        max_relationships: int = 20,
        max_timeline_events: int = 20,
    ):
        """按 batch 顺序仅抽取图谱；时间线在流式外层并行合并（max_timeline_events 此处仅保留签名兼容）。"""
        prepared_docs = prepared_documents if prepared_documents is not None else self._prepare_documents(documents or [])
        if not prepared_docs:
            return
        batches = self._build_batches(prepared_docs)
        n = max(len(batches), 1)
        batch_max_e = max(1, (int(max_entities) + n - 1) // n)
        batch_max_r = max(1, (int(max_relationships) + n - 1) // n)
        _ = max_timeline_events
        partial_results: list[dict] = []
        for batch in batches:
            one = self._extract_single_batch_graph_only(
                scenario_type=scenario_type,
                batch=batch,
                batch_max_entities=batch_max_e,
                batch_max_relationships=batch_max_r,
            )
            partial_results.append(one)
            merged = self._merge_partial_results(partial_results)
            capped = self._apply_hard_limits(
                merged,
                max_entities=int(max_entities),
                max_relationships=int(max_relationships),
                max_timeline_events=0,
            )
            yield len(partial_results), n, capped

    @staticmethod
    def _apply_hard_limits(
        merged: dict,
        *,
        max_entities: int,
        max_relationships: int,
        max_timeline_events: int,
    ) -> dict:
        """合并多 batch 后再次截断，保证不超过用户配置（纯后处理，不引入规则抽取）。"""
        entities = list(merged.get("entities") or [])
        entities.sort(key=lambda x: float(x.get("confidence_score") or 0), reverse=True)
        entities = entities[: max(0, max_entities)]
        names = {(e.get("name") or "").strip() for e in entities if (e.get("name") or "").strip()}

        rels = [r for r in (merged.get("relationships") or []) if _rel_endpoints_ok(r, names)]
        rels.sort(key=lambda x: float(x.get("weight") or x.get("confidence_score") or 0), reverse=True)
        rels = rels[: max(0, max_relationships)]

        events_raw = list(merged.get("timeline_events") or [])
        if max_timeline_events <= 0:
            events: list = []
        else:
            events_raw.sort(key=lambda x: float(x.get("importance_score") or 0), reverse=True)
            events = events_raw[:max_timeline_events]
            for ev in events:
                ren = ev.get("related_entity_names") or []
                if isinstance(ren, list):
                    ev["related_entity_names"] = [str(x) for x in ren if str(x).strip() in names]

        return {
            "entities": entities,
            "relationships": rels,
            "timeline_events": events,
            "meta": merged.get("meta") or {},
        }

    def _prepare_documents(self, documents: list[dict]) -> list[dict]:
        max_workers = min(max(len(documents), 1), 8)
        prepared: list[dict] = [None] * len(documents)  # type: ignore[list-item]
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(self._prepare_single_document, index, doc): index
                for index, doc in enumerate(documents)
            }
            for future in as_completed(future_map):
                index = future_map[future]
                prepared[index] = future.result()
        return [item for item in prepared if item]

    def _prepare_single_document(self, index: int, doc: dict) -> dict:
        content = (doc.get("content_text") or "").strip()
        snippet_limit = max(getattr(settings, "llm_extract_snippet_chars", 3600), 800)
        if len(content) > snippet_limit:
            head = content[: int(snippet_limit * 0.7)]
            tail = content[-int(snippet_limit * 0.3) :]
            content = f"{head}\n...\n{tail}"
        return {
            "id": doc.get("id"),
            "name": doc.get("name"),
            "file_type": doc.get("file_type"),
            "content_text": content,
            "meta_json": {
                "preprocessed": True,
                "original_index": index,
                "original_length": len(doc.get("content_text") or ""),
            },
        }

    def _build_batches(self, documents: list[dict]) -> list[list[dict]]:
        batch_size = max(settings.llm_extract_batch_size, 1)
        return [documents[index : index + batch_size] for index in range(0, len(documents), batch_size)]

    def _extract_single_batch_graph_only(
        self,
        *,
        scenario_type: str,
        batch: list[dict],
        batch_max_entities: int,
        batch_max_relationships: int,
    ) -> dict:
        llm_result = invoke_structured_json_with_raw(
            GraphOnlyExtractionOutput,
            build_graph_only_extraction_prompt(
                scenario_type,
                batch,
                batch_max_entities=batch_max_entities,
                batch_max_relationships=batch_max_relationships,
            ),
            task="extract_graph",
            project_id=self.project_id,
            mode=self.mode,
        )
        parsed = llm_result.parsed
        return {
            "entities": [item.model_dump() for item in parsed.entities],
            "relationships": [item.model_dump() for item in parsed.relationships],
            "timeline_events": [],
            "meta": {
                **(parsed.meta or {}),
                "raw_content": llm_result.raw_content,
                "raw_json_text": llm_result.raw_json_text,
            },
        }

    def _merge_partial_results(self, partial_results: list[dict]) -> dict:
        entities_by_name: dict[str, dict] = {}
        relationships_by_key: dict[tuple[str, str, str], dict] = {}
        timeline_by_key: dict[tuple[str, str], dict] = {}
        raw_results: list[dict] = []

        for result in partial_results:
            raw_results.append(result.get("meta") or {})
            for entity in result.get("entities", []):
                key = (entity.get("name") or "").strip()
                if not key:
                    continue
                existing = entities_by_name.get(key)
                if existing is None or len(entity.get("description") or "") > len(existing.get("description") or ""):
                    entities_by_name[key] = entity
            for relation in result.get("relationships", []):
                key = (
                    (relation.get("from_name") or "").strip(),
                    (relation.get("to_name") or "").strip(),
                    (relation.get("relation_type") or "").strip(),
                )
                if not all(key):
                    continue
                existing = relationships_by_key.get(key)
                if existing is None or float(relation.get("weight") or 0) > float(existing.get("weight") or 0):
                    relationships_by_key[key] = relation
            for event in result.get("timeline_events", []):
                ekey = ((event.get("title") or "").strip(), (event.get("happened_at_label") or "").strip())
                if not ekey[0]:
                    continue
                existing = timeline_by_key.get(ekey)
                if existing is None or float(event.get("importance_score") or 0) > float(existing.get("importance_score") or 0):
                    timeline_by_key[ekey] = event

        return {
            "entities": list(entities_by_name.values()),
            "relationships": list(relationships_by_key.values()),
            "timeline_events": list(timeline_by_key.values()),
            "meta": {"raw_batches": raw_results},
        }


def _rel_endpoints_ok(rel: dict, names: set[str]) -> bool:
    a = (rel.get("from_name") or "").strip()
    b = (rel.get("to_name") or "").strip()
    return a in names and b in names
