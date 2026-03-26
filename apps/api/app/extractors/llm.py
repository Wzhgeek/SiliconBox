from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed

from app.agents.contracts import ExtractionOutput
from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import invoke_structured_json_with_raw
from app.core.config import settings
from app.agents.prompts import build_extraction_prompt
from app.extractors.base import BaseExtractor
from app.extractors.rule import RuleExtractor


class LLMExtractor(BaseExtractor):
    provider_name = "llm"

    def __init__(self, *, project_id=None, mode: str | None = None):
        self.project_id = project_id
        self.mode = mode

    def extract(self, *, scenario_type: str, documents: list[dict]) -> dict:
        try:
            prepared_docs = self._prepare_documents(documents)
            batches = self._build_batches(prepared_docs)
            partial_results = self._extract_batches(scenario_type=scenario_type, batches=batches)
            merged = self._merge_partial_results(partial_results)
            return {
                "entities": [
                    {
                        **item,
                        "attrs_json": {
                            **(item.get("attrs_json") or {}),
                            "source_method": "real_llm",
                        },
                    }
                    for item in merged["entities"]
                ],
                "relationships": [
                    {
                        **item,
                        "attrs_json": {
                            **(item.get("attrs_json") or {}),
                            "source_method": "real_llm",
                        },
                    }
                    for item in merged["relationships"]
                ],
                "timeline_events": [
                    {
                        **item,
                        "payload_json": {
                            **(item.get("payload_json") or {}),
                            "source_method": "real_llm",
                            "llm_raw_extraction": {
                                **build_provider_metadata("extract", project_id=self.project_id, mode=self.mode),
                                "batch_count": len(batches),
                            },
                        },
                    }
                    for item in merged["timeline_events"]
                ],
                "meta": {
                    **(merged.get("meta") or {}),
                    "provider": self.provider_name,
                    "source_method": "real_llm",
                    "batch_count": len(batches),
                    "llm": build_provider_metadata("extract", project_id=self.project_id, mode=self.mode),
                },
            }
        except Exception as exc:
            fallback = RuleExtractor().extract(scenario_type=scenario_type, documents=documents)
            fallback["meta"] = {
                **(fallback.get("meta") or {}),
                "provider": self.provider_name,
                "source_method": "template_fallback",
                "llm_error": f"{type(exc).__name__}: {exc}",
            }
            return fallback

    def _prepare_documents(self, documents: list[dict]) -> list[dict]:
        max_workers = min(max(len(documents), 1), 6)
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
        snippet_limit = max(settings.llm_document_snippet_chars, 800)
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

    def _extract_batches(self, *, scenario_type: str, batches: list[list[dict]]) -> list[dict]:
        max_workers = min(max(len(batches), 1), 4)
        results: list[dict] = [None] * len(batches)  # type: ignore[list-item]
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(self._extract_single_batch, scenario_type=scenario_type, batch=batch): index
                for index, batch in enumerate(batches)
            }
            for future in as_completed(future_map):
                index = future_map[future]
                results[index] = future.result()
        return [item for item in results if item]

    def _extract_single_batch(self, *, scenario_type: str, batch: list[dict]) -> dict:
        llm_result = invoke_structured_json_with_raw(
            ExtractionOutput,
            build_extraction_prompt(scenario_type, batch),
            task="extract",
            project_id=self.project_id,
            mode=self.mode,
        )
        parsed = llm_result.parsed
        return {
            "entities": [item.model_dump() for item in parsed.entities],
            "relationships": [item.model_dump() for item in parsed.relationships],
            "timeline_events": [item.model_dump() for item in parsed.timeline_events],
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
                key = ((event.get("title") or "").strip(), (event.get("happened_at_label") or "").strip())
                if not key[0]:
                    continue
                existing = timeline_by_key.get(key)
                if existing is None or float(event.get("importance_score") or 0) > float(existing.get("importance_score") or 0):
                    timeline_by_key[key] = event

        return {
            "entities": list(entities_by_name.values()),
            "relationships": list(relationships_by_key.values()),
            "timeline_events": list(timeline_by_key.values()),
            "meta": {"raw_batches": raw_results},
        }
