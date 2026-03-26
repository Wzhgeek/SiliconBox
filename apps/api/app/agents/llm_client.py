from __future__ import annotations

import json
import re
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from urllib.parse import urlparse
from typing import Literal
from typing import TypeVar
from uuid import UUID

from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.llm_registry_service import DEFAULT_MODE
from app.services.llm_registry_service import LLMRegistryService

T = TypeVar("T", bound=BaseModel)
LLMTask = Literal[
    "default",
    "extract",
    "simulation_plan",
    "simulation_reflection",
    "simulation_decision",
    "dialogue",
    "graph_judge",
    "report_builder",
    "report_chat",
]


@dataclass(slots=True)
class StructuredLLMResult:
    parsed: BaseModel
    raw_content: str
    raw_json_text: str


_STRUCTURED_RESULT_CACHE: OrderedDict[str, tuple[str, str]] = OrderedDict()
_STRUCTURED_RESULT_CACHE_LIMIT = 256


@dataclass(frozen=True, slots=True)
class ResolvedLLMConfig:
    source: str
    provider_name: str
    provider_kind: str
    base_url: str | None
    api_key: str | None
    model: str | None
    timeout_seconds: int
    max_retries: int
    policy_code: str | None = None


def _resolve_model_for_task(task: LLMTask) -> str | None:
    mapping = {
        "default": settings.llm_model,
        "extract": settings.llm_extract_model or settings.llm_reasoning_model or settings.llm_model,
        "simulation_plan": settings.llm_simulation_model or settings.llm_fast_model or settings.llm_model,
        "simulation_reflection": settings.llm_reflection_model or settings.llm_fast_model or settings.llm_model,
        "simulation_decision": settings.llm_simulation_model or settings.llm_fast_model or settings.llm_model,
        "graph_judge": settings.llm_graph_judge_model or settings.llm_fast_model or settings.llm_model,
        "report_builder": settings.llm_report_model or settings.llm_reasoning_model or settings.llm_model,
        "report_chat": settings.llm_chat_model or settings.llm_reasoning_model or settings.llm_model,
        "dialogue": settings.llm_dialogue_model or settings.llm_fast_model or settings.llm_model,
    }
    return mapping.get(task) or settings.llm_model


def _resolve_provider_name_for_task(task: LLMTask) -> str:
    mapped = settings.llm_task_provider_map_json.get(task) or settings.llm_task_provider_map_json.get("default")
    if mapped:
        return mapped
    return settings.llm_provider_name


_ROUTE_CACHE: OrderedDict[str, ResolvedLLMConfig] = OrderedDict()
_ROUTE_CACHE_LIMIT = 256


def _resolve_llm_config(task: LLMTask, *, project_id: UUID | str | None = None, mode: str | None = None) -> ResolvedLLMConfig:
    normalized_mode = (mode or DEFAULT_MODE).strip() or DEFAULT_MODE
    project_key = str(project_id) if project_id else "global"
    cache_key = f"{task}:{normalized_mode}:{project_key}"
    cached = _ROUTE_CACHE.get(cache_key)
    if cached is not None:
        _ROUTE_CACHE.move_to_end(cache_key)
        return cached

    try:
        db = SessionLocal()
        try:
            resolved = LLMRegistryService(db).resolve_route(
                task_type=task,
                mode=normalized_mode,
                project_id=UUID(str(project_id)) if project_id else None,
            )
        finally:
            db.close()
    except Exception:
        provider_name = _resolve_provider_name_for_task(task)
        provider_entry = settings.llm_providers_json.get(provider_name, {})
        config = ResolvedLLMConfig(
            source="env_fallback",
            provider_name=provider_name,
            provider_kind=str(provider_entry.get("provider_kind") or provider_name),
            base_url=provider_entry.get("base_url") or settings.llm_base_url,
            api_key=provider_entry.get("api_key") or settings.llm_api_key,
            model=str(provider_entry.get("model") or _resolve_model_for_task(task) or "") or None,
            timeout_seconds=int(provider_entry.get("timeout_seconds") or settings.llm_timeout_seconds),
            max_retries=int(provider_entry.get("max_retries") or settings.llm_max_retries),
        )
        _ROUTE_CACHE[cache_key] = config
        _ROUTE_CACHE.move_to_end(cache_key)
        return config

    config = ResolvedLLMConfig(
        source=resolved.source,
        provider_name=resolved.provider_name,
        provider_kind=resolved.provider_kind,
        base_url=resolved.base_url,
        api_key=resolved.api_key,
        model=resolved.model_code or _resolve_model_for_task(task),
        timeout_seconds=resolved.timeout_seconds,
        max_retries=resolved.max_retries,
        policy_code=resolved.policy.policy_code if resolved.policy else None,
    )
    _ROUTE_CACHE[cache_key] = config
    _ROUTE_CACHE.move_to_end(cache_key)
    while len(_ROUTE_CACHE) > _ROUTE_CACHE_LIMIT:
        _ROUTE_CACHE.popitem(last=False)
    return config


@lru_cache(maxsize=64)
def _get_llm(task: LLMTask, project_key: str, mode_key: str) -> ChatOpenAI | None:
    project_id = None if project_key == "global" else project_key
    resolved = _resolve_llm_config(task, project_id=project_id, mode=mode_key)
    if not resolved.api_key or not resolved.model:
        return None

    kwargs: dict = {
        "model": resolved.model,
        "api_key": resolved.api_key,
        "temperature": 0,
        "timeout": resolved.timeout_seconds,
        "max_retries": resolved.max_retries,
    }
    if resolved.base_url:
        kwargs["base_url"] = resolved.base_url
    return ChatOpenAI(**kwargs)


def get_agent_llm(task: LLMTask = "default", *, project_id: UUID | str | None = None, mode: str | None = None) -> ChatOpenAI | None:
    return _get_llm(task, str(project_id) if project_id else "global", (mode or DEFAULT_MODE).strip() or DEFAULT_MODE)


def invoke_structured_json(
    model_cls: type[T],
    prompt: str,
    *,
    task: LLMTask = "default",
    project_id: UUID | str | None = None,
    mode: str | None = None,
) -> T:
    return invoke_structured_json_with_raw(model_cls, prompt, task=task, project_id=project_id, mode=mode).parsed


def invoke_structured_json_with_raw(
    model_cls: type[T],
    prompt: str,
    *,
    task: LLMTask = "default",
    project_id: UUID | str | None = None,
    mode: str | None = None,
) -> StructuredLLMResult:
    llm = get_agent_llm(task, project_id=project_id, mode=mode)
    if llm is None:
        raise RuntimeError("llm_not_configured")

    resolved = _resolve_llm_config(task, project_id=project_id, mode=mode)
    cache_key = _build_cache_key(
        task=task,
        provider_name=resolved.provider_name,
        model_name=resolved.model,
        prompt=prompt,
    )
    cached = _STRUCTURED_RESULT_CACHE.get(cache_key)
    if cached is not None:
        raw_content, raw_json_text = cached
        parsed = model_cls.model_validate(json.loads(raw_json_text))
        _STRUCTURED_RESULT_CACHE.move_to_end(cache_key)
        return StructuredLLMResult(parsed=parsed, raw_content=raw_content, raw_json_text=raw_json_text)

    response = llm.invoke(prompt)
    content = response.content if isinstance(response.content, str) else str(response.content)
    json_text = _extract_json_text(content)
    _remember_structured_result(cache_key, content, json_text)
    parsed = model_cls.model_validate(json.loads(json_text))
    return StructuredLLMResult(parsed=parsed, raw_content=content, raw_json_text=json_text)


def build_provider_metadata(
    task: LLMTask,
    *,
    project_id: UUID | str | None = None,
    mode: str | None = None,
) -> dict[str, str | None]:
    resolved = _resolve_llm_config(task, project_id=project_id, mode=mode)
    return {
        "source": resolved.source,
        "provider": resolved.provider_name,
        "provider_kind": resolved.provider_kind,
        "base_url_host": _base_url_host(resolved.base_url),
        "model": resolved.model,
        "task": task,
        "mode": (mode or DEFAULT_MODE).strip() or DEFAULT_MODE,
        "policy_code": resolved.policy_code,
    }


def clear_llm_runtime_caches() -> None:
    _get_llm.cache_clear()
    _ROUTE_CACHE.clear()
    _STRUCTURED_RESULT_CACHE.clear()


def _extract_json_text(content: str) -> str:
    fenced_match = re.search(r"```json\s*(\{.*?\}|\[.*?\])\s*```", content, re.DOTALL)
    if fenced_match:
        return fenced_match.group(1)

    bracket_match = re.search(r"(\{.*\}|\[.*\])", content, re.DOTALL)
    if bracket_match:
        return bracket_match.group(1)

    raise ValueError("no_json_found_in_llm_response")


def _build_cache_key(*, task: LLMTask, provider_name: str, model_name: str | None, prompt: str) -> str:
    digest = sha256(prompt.encode("utf-8")).hexdigest()
    return f"{provider_name}:{task}:{model_name or 'none'}:{digest}"


def _remember_structured_result(cache_key: str, raw_content: str, raw_json_text: str) -> None:
    _STRUCTURED_RESULT_CACHE[cache_key] = (raw_content, raw_json_text)
    _STRUCTURED_RESULT_CACHE.move_to_end(cache_key)
    while len(_STRUCTURED_RESULT_CACHE) > _STRUCTURED_RESULT_CACHE_LIMIT:
        _STRUCTURED_RESULT_CACHE.popitem(last=False)


def _base_url_host(base_url: str | None) -> str | None:
    if not base_url:
        return None
    return urlparse(base_url).netloc or base_url
