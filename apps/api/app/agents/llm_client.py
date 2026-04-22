from __future__ import annotations

import json
import re
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from time import perf_counter
from urllib.parse import urlparse
from collections.abc import Iterator
from typing import Literal
from typing import TypeVar
from uuid import UUID
import uuid

from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.scenario import LLMCallTrace
from app.repositories.observability import create_llm_call_trace
from app.services.llm_registry_service import DEFAULT_MODE
from app.services.llm_registry_service import LLMRegistryService

T = TypeVar("T", bound=BaseModel)
LLMTask = Literal[
    "default",
    "extract",
    "extract_graph",
    "extract_timeline",
    "agent_init",
    "simulation_plan",
    "simulation_reflection",
    "simulation_decision",
    "dialogue",
    "graph_judge",
    "report_builder",
    "report_builder_executive",
    "report_builder_rounds",
    "report_builder_turning_points",
    "report_builder_agents",
    "report_builder_graph",
    "report_builder_interactions",
    "report_builder_branches",
    "report_builder_risks",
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
        "extract_graph": settings.llm_extract_model or settings.llm_reasoning_model or settings.llm_model,
        "extract_timeline": settings.llm_timeline_model or settings.llm_reasoning_model or settings.llm_extract_model or settings.llm_model,
        "agent_init": settings.llm_agent_init_model or settings.llm_reasoning_model or settings.llm_model,
        "simulation_plan": settings.llm_simulation_model or settings.llm_fast_model or settings.llm_model,
        "simulation_reflection": settings.llm_reflection_model or settings.llm_fast_model or settings.llm_model,
        "simulation_decision": settings.llm_simulation_model or settings.llm_fast_model or settings.llm_model,
        "graph_judge": settings.llm_graph_judge_model or settings.llm_fast_model or settings.llm_model,
        "report_builder": settings.llm_report_model or settings.llm_reasoning_model or settings.llm_model,
        "report_builder_executive": settings.llm_fast_model or settings.llm_report_model or settings.llm_model,
        "report_builder_rounds": settings.llm_report_model or settings.llm_reasoning_model or settings.llm_model,
        "report_builder_turning_points": settings.llm_reasoning_model or settings.llm_report_model or settings.llm_model,
        "report_builder_agents": settings.llm_fast_model or settings.llm_report_model or settings.llm_model,
        "report_builder_graph": settings.llm_report_model or settings.llm_reasoning_model or settings.llm_model,
        "report_builder_interactions": settings.llm_fast_model or settings.llm_report_model or settings.llm_model,
        "report_builder_branches": settings.llm_fast_model or settings.llm_report_model or settings.llm_model,
        "report_builder_risks": settings.llm_reasoning_model or settings.llm_report_model or settings.llm_model,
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

    timeout_sec = resolved.timeout_seconds
    if task in {"extract", "extract_graph", "extract_timeline"}:
        timeout_sec = max(timeout_sec, settings.llm_extract_timeout_seconds)
    if task == "agent_init":
        timeout_sec = max(timeout_sec, settings.llm_extract_timeout_seconds)

    kwargs: dict = {
        "model": resolved.model,
        "api_key": resolved.api_key,
        "temperature": 0,
        "timeout": timeout_sec,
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
        _record_llm_trace(
            task=task,
            project_id=project_id,
            mode=mode,
            resolved=resolved,
            latency_ms=0,
            status="ok",
            cache_hit=True,
            fallback_used=False,
            source_method="cache_hit",
            raw_content=raw_content,
            response=None,
        )
        return StructuredLLMResult(parsed=parsed, raw_content=raw_content, raw_json_text=raw_json_text)

    started = perf_counter()
    try:
        response = llm.invoke(prompt)
        content = response.content if isinstance(response.content, str) else str(response.content)
        json_text = _extract_json_text(content)
        _remember_structured_result(cache_key, content, json_text)
        parsed = model_cls.model_validate(json.loads(json_text))
        _record_llm_trace(
            task=task,
            project_id=project_id,
            mode=mode,
            resolved=resolved,
            latency_ms=int((perf_counter() - started) * 1000),
            status="ok",
            cache_hit=False,
            fallback_used=False,
            source_method="real_llm",
            raw_content=content,
            response=response,
        )
        return StructuredLLMResult(parsed=parsed, raw_content=content, raw_json_text=json_text)
    except Exception as exc:
        _record_llm_trace(
            task=task,
            project_id=project_id,
            mode=mode,
            resolved=resolved,
            latency_ms=int((perf_counter() - started) * 1000),
            status="error",
            cache_hit=False,
            fallback_used=True,
            source_method="template_fallback",
            raw_content=None,
            response=None,
            error=exc,
        )
        raise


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


def invoke_text_with_trace(
    prompt: str,
    *,
    task: LLMTask = "default",
    project_id: UUID | str | None = None,
    mode: str | None = None,
) -> str:
    llm = get_agent_llm(task, project_id=project_id, mode=mode)
    if llm is None:
        raise RuntimeError("llm_not_configured")
    resolved = _resolve_llm_config(task, project_id=project_id, mode=mode)
    started = perf_counter()
    try:
        response = llm.invoke(prompt)
        content = response.content if isinstance(response.content, str) else str(response.content)
        _record_llm_trace(
            task=task,
            project_id=project_id,
            mode=mode,
            resolved=resolved,
            latency_ms=int((perf_counter() - started) * 1000),
            status="ok",
            cache_hit=False,
            fallback_used=False,
            source_method="real_llm",
            raw_content=content,
            response=response,
        )
        return content
    except Exception as exc:
        _record_llm_trace(
            task=task,
            project_id=project_id,
            mode=mode,
            resolved=resolved,
            latency_ms=int((perf_counter() - started) * 1000),
            status="error",
            cache_hit=False,
            fallback_used=True,
            source_method="template_fallback",
            raw_content=None,
            response=None,
            error=exc,
        )
        raise


def _stream_chunk_text(chunk: object) -> str:
    """从 LangChain stream chunk 提取纯文本增量（兼容 str / 多模态 list）。"""
    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                t = block.get("text")
                if isinstance(t, str):
                    parts.append(t)
                else:
                    parts.append(str(block))
            else:
                parts.append(str(block))
        return "".join(parts)
    if content is None:
        return ""
    return str(content)


def iter_text_stream_with_trace(
    prompt: str,
    *,
    task: LLMTask = "default",
    project_id: UUID | str | None = None,
    mode: str | None = None,
) -> Iterator[str]:
    """逐块 yield LLM 文本；结束时写一条 trace（聚合全文）。"""
    llm = get_agent_llm(task, project_id=project_id, mode=mode)
    if llm is None:
        raise RuntimeError("llm_not_configured")
    resolved = _resolve_llm_config(task, project_id=project_id, mode=mode)
    started = perf_counter()
    aggregated: list[str] = []
    try:
        for chunk in llm.stream(prompt):
            piece = _stream_chunk_text(chunk)
            if piece:
                aggregated.append(piece)
                yield piece
        content = "".join(aggregated)
        _record_llm_trace(
            task=task,
            project_id=project_id,
            mode=mode,
            resolved=resolved,
            latency_ms=int((perf_counter() - started) * 1000),
            status="ok",
            cache_hit=False,
            fallback_used=False,
            source_method="real_llm_stream",
            raw_content=content,
            response=None,
        )
    except Exception as exc:
        _record_llm_trace(
            task=task,
            project_id=project_id,
            mode=mode,
            resolved=resolved,
            latency_ms=int((perf_counter() - started) * 1000),
            status="error",
            cache_hit=False,
            fallback_used=True,
            source_method="template_fallback",
            raw_content=("".join(aggregated) if aggregated else None),
            response=None,
            error=exc,
        )
        raise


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


def _record_llm_trace(
    *,
    task: LLMTask,
    project_id: UUID | str | None,
    mode: str | None,
    resolved: ResolvedLLMConfig,
    latency_ms: int,
    status: str,
    cache_hit: bool,
    fallback_used: bool,
    source_method: str,
    raw_content: str | None,
    response,
    error: Exception | None = None,
) -> None:
    usage = getattr(response, "response_metadata", {}) if response is not None else {}
    token_usage = usage.get("token_usage", {}) if isinstance(usage, dict) else {}
    db = SessionLocal()
    try:
        create_llm_call_trace(
            db,
            LLMCallTrace(
                id=uuid.uuid4(),
                project_id=UUID(str(project_id)) if project_id else None,
                run_id=None,
                report_id=None,
                job_id=None,
                task_type=task,
                mode=(mode or DEFAULT_MODE).strip() or DEFAULT_MODE,
                provider_code=resolved.provider_name,
                model_code=resolved.model,
                source_method=source_method,
                latency_ms=max(latency_ms, 0),
                prompt_tokens=token_usage.get("prompt_tokens"),
                completion_tokens=token_usage.get("completion_tokens"),
                total_tokens=token_usage.get("total_tokens"),
                cache_hit=cache_hit,
                fallback_used=fallback_used,
                status=status,
                error_code=type(error).__name__ if error else None,
                error_message=str(error) if error else None,
                meta_json={
                    "provider_kind": resolved.provider_kind,
                    "base_url_host": _base_url_host(resolved.base_url),
                    "policy_code": resolved.policy_code,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "raw_content_preview": (raw_content or "")[:500],
                },
            ),
        )
    except Exception:
        pass
    finally:
        db.close()


def ping_openai_compatible_chat(
    *,
    base_url: str | None,
    api_key: str,
    model_code: str,
    timeout_seconds: int = 15,
) -> tuple[bool, str, int]:
    """返回 (ok, message, latency_ms)。"""
    from langchain_core.messages import HumanMessage
    from langchain_openai import ChatOpenAI

    if not api_key.strip() or not model_code.strip():
        return False, "api_key 或 model_code 为空", 0
    t0 = perf_counter()
    try:
        llm = ChatOpenAI(
            model=model_code,
            api_key=api_key,
            base_url=base_url or None,
            timeout=float(timeout_seconds),
            max_retries=0,
        )
        resp = llm.invoke([HumanMessage(content='请只回复一个字："通"')])
        text = str(getattr(resp, "content", "") or "").strip() or str(resp).strip()
        ms = max(0, int((perf_counter() - t0) * 1000))
        preview = text.replace("\n", " ")
        if len(preview) > 120:
            preview = preview[:120] + "…"
        return True, preview or "连接成功", ms
    except Exception as exc:  # noqa: BLE001
        ms = max(0, int((perf_counter() - t0) * 1000))
        return False, f"{type(exc).__name__}: {exc}", ms
