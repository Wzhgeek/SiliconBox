from __future__ import annotations

import logging
import json
import re
import threading
import time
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

from pydantic import BaseModel

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.scenario import LLMCallTrace
from app.repositories.observability import create_llm_call_trace
from app.services.llm_adapters import AdapterRouteConfig
from app.services.llm_adapters import get_adapter_for_transport
from app.services.llm_registry_service import ACTION_DENY
from app.services.llm_registry_service import DEFAULT_MODE
from app.services.llm_registry_service import LLMRegistryService
from app.agents.contracts import ToolCallResult
from app.agents.contracts import ToolLoopResult

logger = logging.getLogger(__name__)


class _RateLimiter:
    _instance: _RateLimiter | None = None
    _lock = threading.Lock()

    def __init__(self, max_calls: int = 60, window_seconds: int = 60):
        self._max_calls = max_calls
        self._window = window_seconds
        self._timestamps: list[float] = []
        self._mu = threading.Lock()

    @classmethod
    def get(cls) -> _RateLimiter:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def acquire(self, task: str = "default") -> bool:
        now = time.monotonic()
        with self._mu:
            cutoff = now - self._window
            self._timestamps = [t for t in self._timestamps if t > cutoff]
            if len(self._timestamps) >= self._max_calls:
                return False
            self._timestamps.append(now)
            return True

    def wait_if_needed(self, task: str = "default") -> None:
        while not self.acquire(task):
            time.sleep(0.5)


class _CircuitBreaker:
    _instances: dict[str, _CircuitBreaker] = {}
    _lock = threading.Lock()

    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 30):
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._failure_count = 0
        self._last_failure_time: float = 0.0
        self._state: str = "closed"
        self._mu = threading.Lock()

    @classmethod
    def for_task(cls, task: str) -> _CircuitBreaker:
        with cls._lock:
            if task not in cls._instances:
                cls._instances[task] = cls()
            return cls._instances[task]

    @property
    def is_open(self) -> bool:
        with self._mu:
            if self._state == "open":
                if time.monotonic() - self._last_failure_time > self._recovery_timeout:
                    self._state = "half_open"
                    return False
                return True
            return False

    def record_success(self) -> None:
        with self._mu:
            self._failure_count = 0
            self._state = "closed"

    def record_failure(self) -> None:
        with self._mu:
            self._failure_count += 1
            self._last_failure_time = time.monotonic()
            if self._failure_count >= self._failure_threshold:
                self._state = "open"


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
    "plot_development",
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
    "agent_tool_loop",
]


@dataclass(slots=True)
class StructuredLLMResult:
    parsed: BaseModel
    raw_content: str
    raw_json_text: str


@dataclass(frozen=True, slots=True)
class ResolvedLLMConfig:
    source: str
    provider_name: str
    provider_kind: str
    transport_kind: str
    endpoint_type: str
    base_url: str | None
    api_key: str | None
    model: str | None
    timeout_seconds: int
    max_retries: int
    policy_code: str | None = None
    candidate_id: str | None = None
    order_no: int = 1


@dataclass(frozen=True, slots=True)
class ResolvedLLMPlan:
    source: str
    action_type: str
    candidates: list[ResolvedLLMConfig]
    policy_code: str | None = None


@dataclass(slots=True)
class SimpleLLMResponse:
    content: str
    response_metadata: dict


@dataclass(slots=True)
class SimpleStreamChunk:
    content: str


class AdapterBackedLLM:
    def __init__(self, candidates: list[ResolvedLLMConfig]):
        self.candidates = candidates
        self.last_used: ResolvedLLMConfig | None = None
        self.last_fallback_used: bool = False

    def _candidate_request(self, candidate: ResolvedLLMConfig) -> AdapterRouteConfig:
        return AdapterRouteConfig(
            provider_code=candidate.provider_name,
            provider_kind=candidate.provider_kind,
            transport_kind=candidate.transport_kind,
            endpoint_type=candidate.endpoint_type,
            base_url=candidate.base_url,
            api_key=candidate.api_key,
            model=str(candidate.model or ""),
            timeout_seconds=int(candidate.timeout_seconds),
            max_retries=int(candidate.max_retries),
            extra={},
        )

    def invoke(self, prompt: str) -> SimpleLLMResponse:
        import time as _time

        errors: list[str] = []
        for idx, candidate in enumerate(self.candidates):
            adapter = get_adapter_for_transport(candidate.transport_kind, candidate.provider_kind)
            cfg = self._candidate_request(candidate)
            retries = max(int(candidate.max_retries), 0)
            for attempt in range(retries + 1):
                try:
                    resp = adapter.invoke(prompt, cfg)
                    self.last_used = candidate
                    self.last_fallback_used = idx > 0
                    return SimpleLLMResponse(
                        content=str(resp.content or ""),
                        response_metadata={
                            "token_usage": resp.usage or {},
                            "_resolved_provider_code": candidate.provider_name,
                            "_resolved_provider_kind": candidate.provider_kind,
                            "_resolved_transport_kind": candidate.transport_kind,
                            "_resolved_endpoint_type": candidate.endpoint_type,
                            "_resolved_model_code": candidate.model,
                            "_resolved_policy_code": candidate.policy_code,
                            "_resolved_candidate_id": candidate.candidate_id,
                            "_fallback_used": idx > 0,
                            "_adapter_name": resp.adapter_name,
                        },
                    )
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{candidate.provider_name}/{candidate.model}: {type(exc).__name__}: {exc}")
                    if attempt < retries:
                        _time.sleep(2.0 * (attempt + 1))
                    continue
        raise RuntimeError("all_llm_candidates_failed: " + " | ".join(errors[-5:]))

    def stream(self, prompt: str):
        errors: list[str] = []
        for idx, candidate in enumerate(self.candidates):
            adapter = get_adapter_for_transport(candidate.transport_kind, candidate.provider_kind)
            cfg = self._candidate_request(candidate)
            emitted = False
            try:
                for piece in adapter.stream(prompt, cfg):
                    emitted = True
                    self.last_used = candidate
                    self.last_fallback_used = idx > 0
                    yield SimpleStreamChunk(content=piece)
                if emitted:
                    return
                # Fallback when stream returns no chunks.
                resp = adapter.invoke(prompt, cfg)
                if resp.content:
                    self.last_used = candidate
                    self.last_fallback_used = idx > 0
                    yield SimpleStreamChunk(content=str(resp.content))
                    return
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{candidate.provider_name}/{candidate.model}: {type(exc).__name__}: {exc}")
                continue
        raise RuntimeError("all_llm_candidates_stream_failed: " + " | ".join(errors[-5:]))


_STRUCTURED_RESULT_CACHE: OrderedDict[str, tuple[str, str]] = OrderedDict()
_STRUCTURED_RESULT_CACHE_LIMIT = 256
_ROUTE_CACHE: OrderedDict[str, ResolvedLLMPlan] = OrderedDict()
_ROUTE_CACHE_LIMIT = 256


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
        "plot_development": settings.llm_fast_model or settings.llm_simulation_model or settings.llm_model,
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


def _fallback_plan(task: LLMTask) -> ResolvedLLMPlan:
    provider_name = _resolve_provider_name_for_task(task)
    provider_entry = settings.llm_providers_json.get(provider_name, {})
    provider_kind = str(provider_entry.get("provider_kind") or provider_name)
    transport_kind = str(provider_entry.get("transport_kind") or provider_kind)
    endpoint_type = str(provider_entry.get("endpoint_type") or "chat_completions")
    candidate = ResolvedLLMConfig(
        source="env_fallback",
        provider_name=provider_name,
        provider_kind=provider_kind,
        transport_kind=transport_kind,
        endpoint_type=endpoint_type,
        base_url=provider_entry.get("base_url") or settings.llm_base_url,
        api_key=provider_entry.get("api_key") or settings.llm_api_key,
        model=str(provider_entry.get("model") or _resolve_model_for_task(task) or "") or None,
        timeout_seconds=int(provider_entry.get("timeout_seconds") or settings.llm_timeout_seconds),
        max_retries=int(provider_entry.get("max_retries") or settings.llm_max_retries),
    )
    return ResolvedLLMPlan(source="env_fallback", action_type="route", candidates=[candidate])


def _resolve_llm_plan(task: LLMTask, *, project_id: UUID | str | None = None, mode: str | None = None) -> ResolvedLLMPlan:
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
        if settings.llm_providers_json:
            raise
        plan = _fallback_plan(task)
        _ROUTE_CACHE[cache_key] = plan
        _ROUTE_CACHE.move_to_end(cache_key)
        return plan

    candidates = [
        ResolvedLLMConfig(
            source=item.source,
            provider_name=item.provider_name,
            provider_kind=item.provider_kind,
            transport_kind=item.transport_kind,
            endpoint_type=item.endpoint_type,
            base_url=item.base_url,
            api_key=item.api_key,
            model=item.model_code or _resolve_model_for_task(task),
            timeout_seconds=item.timeout_seconds,
            max_retries=item.max_retries,
            policy_code=item.policy_code,
            candidate_id=str(item.candidate_id) if item.candidate_id else None,
            order_no=item.order_no,
        )
        for item in resolved.candidates
    ]
    if not candidates and resolved.action_type != ACTION_DENY:
        candidates = [
            ResolvedLLMConfig(
                source=resolved.source,
                provider_name=resolved.provider_name,
                provider_kind=resolved.provider_kind,
                transport_kind=resolved.transport_kind,
                endpoint_type=resolved.endpoint_type,
                base_url=resolved.base_url,
                api_key=resolved.api_key,
                model=resolved.model_code or _resolve_model_for_task(task),
                timeout_seconds=resolved.timeout_seconds,
                max_retries=resolved.max_retries,
                policy_code=resolved.policy.policy_code if resolved.policy else None,
            )
        ]
    plan = ResolvedLLMPlan(
        source=resolved.source,
        action_type=resolved.action_type,
        candidates=candidates,
        policy_code=resolved.policy.policy_code if resolved.policy else None,
    )
    _ROUTE_CACHE[cache_key] = plan
    _ROUTE_CACHE.move_to_end(cache_key)
    while len(_ROUTE_CACHE) > _ROUTE_CACHE_LIMIT:
        _ROUTE_CACHE.popitem(last=False)
    return plan


def _candidate_has_required_credentials(candidate: ResolvedLLMConfig) -> bool:
    if str(candidate.transport_kind or "").lower() in {"ollama"}:
        return bool(candidate.model)
    return bool(candidate.model and candidate.api_key)


@lru_cache(maxsize=64)
def _get_llm(task: LLMTask, project_key: str, mode_key: str) -> AdapterBackedLLM | None:
    project_id = None if project_key == "global" else project_key
    plan = _resolve_llm_plan(task, project_id=project_id, mode=mode_key)
    if plan.action_type == ACTION_DENY:
        return None
    candidates = [candidate for candidate in plan.candidates if _candidate_has_required_credentials(candidate)]
    if not candidates:
        return None

    # Boost timeout for extraction-like and simulation workloads.
    boosted: list[ResolvedLLMConfig] = []
    _sim_tasks = {"simulation_plan", "simulation_decision", "simulation_reflection", "dialogue", "graph_judge"}
    for candidate in candidates:
        timeout_sec = candidate.timeout_seconds
        if task in {"extract", "extract_graph", "extract_timeline", "agent_init"}:
            timeout_sec = max(timeout_sec, settings.llm_extract_timeout_seconds)
        if task in _sim_tasks:
            timeout_sec = max(timeout_sec, settings.llm_simulation_timeout_seconds)
        boosted.append(
            ResolvedLLMConfig(
                source=candidate.source,
                provider_name=candidate.provider_name,
                provider_kind=candidate.provider_kind,
                transport_kind=candidate.transport_kind,
                endpoint_type=candidate.endpoint_type,
                base_url=candidate.base_url,
                api_key=candidate.api_key,
                model=candidate.model,
                timeout_seconds=timeout_sec,
                max_retries=max(candidate.max_retries, 0),
                policy_code=candidate.policy_code,
                candidate_id=candidate.candidate_id,
                order_no=candidate.order_no,
            )
        )
    return AdapterBackedLLM(boosted)


def get_agent_llm(task: LLMTask = "default", *, project_id: UUID | str | None = None, mode: str | None = None) -> AdapterBackedLLM | None:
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


def _plan_primary_config(task: LLMTask, *, project_id: UUID | str | None = None, mode: str | None = None) -> ResolvedLLMConfig | None:
    plan = _resolve_llm_plan(task, project_id=project_id, mode=mode)
    if not plan.candidates:
        return None
    return plan.candidates[0]


def _response_resolved_override(default_resolved: ResolvedLLMConfig | None, response_metadata: dict) -> ResolvedLLMConfig | None:
    if default_resolved is None:
        return None
    provider = response_metadata.get("_resolved_provider_code")
    model = response_metadata.get("_resolved_model_code")
    transport = response_metadata.get("_resolved_transport_kind")
    if not provider and not model and not transport:
        return default_resolved
    return ResolvedLLMConfig(
        source=default_resolved.source,
        provider_name=str(provider or default_resolved.provider_name),
        provider_kind=str(response_metadata.get("_resolved_provider_kind") or default_resolved.provider_kind),
        transport_kind=str(transport or default_resolved.transport_kind),
        endpoint_type=str(response_metadata.get("_resolved_endpoint_type") or default_resolved.endpoint_type),
        base_url=default_resolved.base_url,
        api_key=default_resolved.api_key,
        model=str(model or default_resolved.model or "") or None,
        timeout_seconds=default_resolved.timeout_seconds,
        max_retries=default_resolved.max_retries,
        policy_code=str(response_metadata.get("_resolved_policy_code") or default_resolved.policy_code or "") or None,
        candidate_id=str(response_metadata.get("_resolved_candidate_id") or default_resolved.candidate_id or "") or None,
        order_no=default_resolved.order_no,
    )


def invoke_structured_json_with_raw(
    model_cls: type[T],
    prompt: str,
    *,
    task: LLMTask = "default",
    project_id: UUID | str | None = None,
    mode: str | None = None,
    timeout: int | None = None,
) -> StructuredLLMResult:
    _rate_limiter = _RateLimiter.get()
    _rate_limiter.wait_if_needed(task)

    circuit = _CircuitBreaker.for_task(task)
    if circuit.is_open:
        raise RuntimeError(f"circuit_breaker_open:{task}")

    llm = get_agent_llm(task, project_id=project_id, mode=mode)
    if llm is None:
        raise RuntimeError("llm_not_configured")
    if timeout is not None:
        for c in llm.candidates:
            object.__setattr__(c, "timeout_seconds", timeout)

    resolved_default = _plan_primary_config(task, project_id=project_id, mode=mode)
    provider_name = resolved_default.provider_name if resolved_default else "unknown"
    model_name = resolved_default.model if resolved_default else None
    cache_key = _build_cache_key(
        task=task,
        provider_name=provider_name,
        model_name=model_name,
        prompt=prompt,
    )
    cached = _STRUCTURED_RESULT_CACHE.get(cache_key)
    if cached is not None:
        raw_content, raw_json_text = cached
        parsed = model_cls.model_validate(json.loads(raw_json_text))
        _STRUCTURED_RESULT_CACHE.move_to_end(cache_key)
        if resolved_default is not None:
            _record_llm_trace(
                task=task,
                project_id=project_id,
                mode=mode,
                resolved=resolved_default,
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
        resolved = _response_resolved_override(resolved_default, response.response_metadata or {})
        if resolved is not None:
            _record_llm_trace(
                task=task,
                project_id=project_id,
                mode=mode,
                resolved=resolved,
                latency_ms=int((perf_counter() - started) * 1000),
                status="ok",
                cache_hit=False,
                fallback_used=bool((response.response_metadata or {}).get("_fallback_used")),
                source_method="real_llm",
                raw_content=content,
                response=response,
            )
        circuit.record_success()
        return StructuredLLMResult(parsed=parsed, raw_content=content, raw_json_text=json_text)
    except Exception as exc:
        circuit.record_failure()
        if resolved_default is not None:
            _record_llm_trace(
                task=task,
                project_id=project_id,
                mode=mode,
                resolved=resolved_default,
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
    try:
        resolved = _plan_primary_config(task, project_id=project_id, mode=mode)
    except Exception as exc:
        return {
            "source": "resolution_error",
            "provider": None,
            "provider_kind": None,
            "transport_kind": None,
            "endpoint_type": None,
            "base_url_host": None,
            "model": None,
            "task": task,
            "mode": (mode or DEFAULT_MODE).strip() or DEFAULT_MODE,
            "policy_code": None,
            "error": f"{type(exc).__name__}: {exc}",
        }
    if resolved is None:
        return {
            "source": "none",
            "provider": None,
            "provider_kind": None,
            "transport_kind": None,
            "endpoint_type": None,
            "base_url_host": None,
            "model": None,
            "task": task,
            "mode": (mode or DEFAULT_MODE).strip() or DEFAULT_MODE,
            "policy_code": None,
        }
    return {
        "source": resolved.source,
        "provider": resolved.provider_name,
        "provider_kind": resolved.provider_kind,
        "transport_kind": resolved.transport_kind,
        "endpoint_type": resolved.endpoint_type,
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
    resolved_default = _plan_primary_config(task, project_id=project_id, mode=mode)
    started = perf_counter()
    try:
        response = llm.invoke(prompt)
        content = response.content if isinstance(response.content, str) else str(response.content)
        resolved = _response_resolved_override(resolved_default, response.response_metadata or {})
        if resolved is not None:
            _record_llm_trace(
                task=task,
                project_id=project_id,
                mode=mode,
                resolved=resolved,
                latency_ms=int((perf_counter() - started) * 1000),
                status="ok",
                cache_hit=False,
                fallback_used=bool((response.response_metadata or {}).get("_fallback_used")),
                source_method="real_llm",
                raw_content=content,
                response=response,
            )
        return content
    except Exception as exc:
        if resolved_default is not None:
            _record_llm_trace(
                task=task,
                project_id=project_id,
                mode=mode,
                resolved=resolved_default,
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


_COMPACT_CUTOFF = 0.75  # compress when 75% of budget is used


def _compact_conversation(conversation: list[str], max_tokens: int) -> None:
    """Compress old tool results into short summaries when token budget exceeded.

    Strategy:
      1. Rough-estimate token count (chars / 1.5 for CJK-heavy text).
      2. If within budget, do nothing.
      3. Otherwise, compress the oldest [工具结果] entries into one-liners,
         starting from the oldest, until the budget is satisfied.
      4. The system prompt and the most recent tool result are always kept intact.
    """
    current_chars = sum(len(entry) for entry in conversation)
    estimated_tokens = current_chars / 1.5
    budget_chars = int(max_tokens * 1.5)
    if estimated_tokens <= max_tokens * _COMPACT_CUTOFF:
        return

    # Find all [工具结果] / [工具错误] entry indices (after index 0 = system prompt)
    result_indices: list[int] = []
    for i, entry in enumerate(conversation):
        if i == 0:
            continue  # skip system prompt
        stripped = entry.strip()
        if stripped.startswith("[工具结果]") or stripped.startswith("[工具错误]"):
            result_indices.append(i)

    # Keep the last result intact, compress older ones
    for idx in result_indices[:-1]:
        entry = conversation[idx]
        # Extract first meaningful line for summary
        summary_line = entry.split("\n")[0][:80]
        if "找到" in entry:
            nodes_match = re.search(r"(\d+)\s*个(关联)?节点", entry)
            edges_match = re.search(r"(\d+)\s*条关系", entry)
            entities_match = re.search(r"(\d+)\s*个实体", entry)
            events_match = re.search(r"(\d+)\s*个事件", entry)
            parts = []
            if nodes_match: parts.append(f"{nodes_match.group(1)}个节点")
            if edges_match: parts.append(f"{edges_match.group(1)}条关系")
            if entities_match: parts.append(f"{entities_match.group(1)}个实体")
            if events_match: parts.append(f"{events_match.group(1)}个事件")
            if parts:
                conversation[idx] = f"[工具结果·压缩] {'，'.join(parts)}"
                continue
        # Fallback: generic compression
        conversation[idx] = f"[工具结果·压缩] {summary_line}（详情已压缩）"

        # Recheck budget after each compression
        current_chars = sum(len(e) for e in conversation)
        if current_chars <= budget_chars:
            break


def invoke_tool_loop(
    *,
    system_prompt: str,
    task: LLMTask = "agent_tool_loop",
    project_id: UUID | str | None = None,
    mode: str | None = None,
    max_turns: int = 3,
    agent_states: list[dict] | None = None,
    interaction_sessions: list[dict] | None = None,
) -> ToolLoopResult:
    """Run a multi-turn tool-calling loop with the LLM.

    The LLM is given a system prompt with tool definitions.  It can either:
      - Output a tool call: {"_tool": "...", "args": {...}}
      - Output a final response (terminates the loop)

    Each tool result is appended to the conversation history and the LLM
    is re-invoked until max_turns is reached or a final response is given.

    Args:
        system_prompt: The initial system prompt for the LLM.
        task: LLMTask type for routing.
        project_id: Scopes tool queries to a project.
        mode: LLM mode setting.
        max_turns: Maximum number of tool-calling rounds.
        agent_states: In-memory agent state list for check_status tool.
        interaction_sessions: In-memory interaction session list for search_interactions tool.

    Returns:
        ToolLoopResult with the final response and all intermediate tool calls.
    """
    # Lazy imports to avoid circular dependency via app.simulation
    from app.simulation.tool_executor import ToolExecutor  # noqa: PLC0415
    from app.simulation.tool_executor import definitions_for_prompt  # noqa: PLC0415
    llm = get_agent_llm(task, project_id=project_id, mode=mode)
    if llm is None:
        logger.warning("LLM not configured for agent_tool_loop; returning empty result")
        return ToolLoopResult(
            final_response="",
            tool_calls=[],
            turn_count=0,
            terminated_by="llm_unconfigured",
        )

    # Build the full system prompt with tool definitions
    tools_desc = definitions_for_prompt()
    full_system = f"{system_prompt}\n\n---\n\n{tools_desc}"

    # Prepare executor with agent state and interaction data for check_status / search_interactions
    executor = (
        ToolExecutor(
            project_id=str(project_id),
            agent_states=agent_states,
            interaction_sessions=interaction_sessions,
        )
        if project_id
        else None
    )

    conversation: list[str] = [full_system]
    tool_calls: list[ToolCallResult] = []
    turn_count = 0
    terminated_by = "max_turns"
    final_response = ""
    _initial_response_seen = False
    _consecutive_tool_calls = 0

    for turn in range(max_turns):
        turn_count += 1
        # Build the full prompt from conversation history
        prompt_parts = list(conversation)
        prompt_parts.append(
            f"\n[第{turn_count}轮] 调用工具或输出决策："
        )
        full_prompt = "\n".join(prompt_parts)

        try:
            raw = invoke_text_with_trace(
                full_prompt,
                task=task,
                project_id=project_id,
                mode=mode,
            )
        except Exception as exc:
            # If LLM fails, terminate early
            tool_calls.append(ToolCallResult(
                tool_name="__llm_error__",
                arguments={},
                result="",
                error=f"{type(exc).__name__}: {exc}",
                success=False,
            ))
            terminated_by = "llm_error"
            break

        # Check if response is a tool call
        tool_call = _parse_tool_call(raw)
        if tool_call is None and not _initial_response_seen:
            # First turn: LLM didn't output a tool call.
            # Check if it's a valid decision JSON — if not, the LLM doesn't
            # understand the tool-calling format and we should exit early.
            _initial_response_seen = True
            try:
                maybe_json = json.loads(raw) if raw.strip().startswith("{") else None
            except json.JSONDecodeError:
                maybe_json = None
            if maybe_json and isinstance(maybe_json, dict) and maybe_json.get("selected_action_type"):
                # Valid decision JSON -> treat as final response
                final_response = raw
                terminated_by = "llm_final"
                break
            # LLM doesn't understand tool-calling -> exit, caller will fallback
            terminated_by = "llm_no_tool_support"
            break

        _initial_response_seen = True

        if tool_call is not None:
            tool_name, tool_args = tool_call
            tool_result = {"success": False, "result": "", "error": "ToolExecutor not available"}

            if executor:
                tool_result = executor.execute(tool_name, tool_args)

            tcr = ToolCallResult(
                tool_name=tool_name,
                arguments=tool_args,
                result=tool_result.get("result", ""),
                error=tool_result.get("error"),
                success=tool_result.get("success", False),
            )
            tool_calls.append(tcr)

            # If too many consecutive tool calls without a decision, bail out
            _consecutive_tool_calls += 1
            if _consecutive_tool_calls >= 3:
                terminated_by = "too_many_tool_calls"
                break

            # Append tool call + result to conversation
            result_text = tcr.result if tcr.success else (tcr.error or "")
            conversation.append(f"\n[工具调用] {tool_name}({tool_args})")
            if tcr.success:
                conversation.append(f"[工具结果]\n{result_text}")
            else:
                conversation.append(f"[工具错误] {result_text}")

            # Token-budget-aware conversation compaction.
            # Instead of hard entry-count truncation, compress OLD tool results
            # into short summaries when the total estimated token count exceeds budget.
            _compact_conversation(conversation, max_tokens=3500)

            continue

        # Not a tool call -> treat as final response
        _consecutive_tool_calls = 0  # reset counter
        final_response = raw
        terminated_by = "llm_final"
        break

    return ToolLoopResult(
        final_response=final_response,
        tool_calls=tool_calls,
        turn_count=turn_count,
        terminated_by=terminated_by,
    )


def _parse_tool_call(raw: str) -> tuple[str, dict] | None:
    """Parse a tool call JSON from LLM output.

    Expected format: {"_tool": "graph_traverse", "args": {...}}

    Tries multiple extraction strategies:
      1. Fenced ```json ... ``` block
      2. First { ... } top-level JSON object
      3. Raw JSON parse of the entire string

    Returns (tool_name, args_dict) or None if not a tool call.
    """
    candidates: list[str] = []

    # Strategy 1: fenced code block
    fenced = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", raw, re.DOTALL)
    if fenced:
        candidates.append(fenced.group(1))

    # Strategy 2: first { ... } bracket pair
    bracket = re.search(r"(\{.*\})", raw, re.DOTALL)
    if bracket:
        candidates.append(bracket.group(1))

    # Strategy 3: entire string
    stripped = raw.strip()
    if stripped.startswith("{"):
        candidates.append(stripped)

    for json_text in candidates:
        try:
            data = json.loads(json_text)
            if isinstance(data, dict) and "_tool" in data:
                tool_name = str(data["_tool"]).strip()
                args = dict(data.get("args", {}))
                if tool_name:
                    return tool_name, args
        except (json.JSONDecodeError, ValueError):
            continue
    return None


def _stream_chunk_text(chunk: object) -> str:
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
    llm = get_agent_llm(task, project_id=project_id, mode=mode)
    if llm is None:
        raise RuntimeError("llm_not_configured")
    resolved_default = _plan_primary_config(task, project_id=project_id, mode=mode)
    started = perf_counter()
    aggregated: list[str] = []
    try:
        for chunk in llm.stream(prompt):
            piece = _stream_chunk_text(chunk)
            if piece:
                aggregated.append(piece)
                yield piece
        content = "".join(aggregated)
        resolved = llm.last_used or resolved_default
        if resolved is not None:
            _record_llm_trace(
                task=task,
                project_id=project_id,
                mode=mode,
                resolved=resolved,
                latency_ms=int((perf_counter() - started) * 1000),
                status="ok",
                cache_hit=False,
                fallback_used=bool(llm.last_fallback_used),
                source_method="real_llm_stream",
                raw_content=content,
                response=None,
            )
    except Exception as exc:
        if resolved_default is not None:
            _record_llm_trace(
                task=task,
                project_id=project_id,
                mode=mode,
                resolved=resolved_default,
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
    # Try fenced code block first (non-greedy to get innermost match)
    fenced_match = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", content, re.DOTALL)
    if fenced_match:
        return fenced_match.group(1)

    # For bare brackets, use a balanced-brace approach to avoid greedy
    # over-matching across multiple JSON objects.
    # Try to find the outermost balanced { } or [ ] pair.
    bracket_match = _find_balanced_json(content)
    if bracket_match:
        return bracket_match

    raise ValueError("no_json_found_in_llm_response")


def _find_balanced_json(content: str) -> str | None:
    """Find the outermost balanced JSON object/array in content.
    
    Handles nested braces/brackets correctly by tracking depth,
    avoiding the greedy .* over-matching problem.
    """
    start = -1
    depth = 0
    open_char = None
    for i, ch in enumerate(content):
        if start == -1:
            if ch == '{':
                start = i
                open_char = '}'
                depth = 1
            elif ch == '[':
                start = i
                open_char = ']'
                depth = 1
        else:
            if ch == '{' and open_char == '}':
                depth += 1
            elif ch == '[' and open_char == ']':
                depth += 1
            elif ch == open_char:
                depth -= 1
                # Only count closing chars that match the outer type
                if depth == 0:
                    return content[start:i + 1]
            elif ch == ('}' if open_char == '}' else ']') and open_char != ch:
                # Mismatched closer for the other type — track as depth change
                # only if it's nested inside the same type
                pass
    return None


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
                    "transport_kind": resolved.transport_kind,
                    "endpoint_type": resolved.endpoint_type,
                    "base_url_host": _base_url_host(resolved.base_url),
                    "policy_code": resolved.policy_code,
                    "candidate_id": resolved.candidate_id,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "raw_content_preview": (raw_content or "")[:500],
                },
            ),
        )
    except Exception:
        logger.error(
            "Failed to record LLM call trace for provider=%s model=%s task=%s",
            resolved.provider_name,
            resolved.model,
            task,
        )
    finally:
        db.close()


def _transport_requires_api_key(transport_kind: str | None, provider_kind: str | None) -> bool:
    tk = str(transport_kind or provider_kind or "").strip().lower()
    return tk not in {"ollama"}


def ping_model_connectivity(
    *,
    provider_code: str,
    provider_kind: str,
    transport_kind: str | None,
    endpoint_type: str | None,
    base_url: str | None,
    api_key: str | None,
    model_code: str,
    timeout_seconds: int = 15,
    extra_config: dict | None = None,
) -> tuple[bool, str, int]:
    if not model_code.strip():
        return False, "model_code 为空", 0
    if _transport_requires_api_key(transport_kind, provider_kind) and not (api_key or "").strip():
        return False, "供应商未配置 API Key", 0

    t0 = perf_counter()
    try:
        adapter = get_adapter_for_transport(transport_kind, provider_kind)
        resp = adapter.invoke(
            '请只回复一个字："通"',
            AdapterRouteConfig(
                provider_code=provider_code,
                provider_kind=provider_kind,
                transport_kind=str(transport_kind or provider_kind or "openai_compatible"),
                endpoint_type=str(endpoint_type or "chat_completions"),
                base_url=base_url or None,
                api_key=api_key or None,
                model=model_code,
                timeout_seconds=int(timeout_seconds),
                max_retries=0,
                extra=extra_config or {},
            ),
        )
        text = str(resp.content or "").strip()
        ms = max(0, int((perf_counter() - t0) * 1000))
        preview = text.replace("\n", " ")
        if len(preview) > 120:
            preview = preview[:120] + "..."
        return True, preview or "连接成功", ms
    except Exception as exc:  # noqa: BLE001
        ms = max(0, int((perf_counter() - t0) * 1000))
        return False, f"{type(exc).__name__}: {exc}", ms


def ping_openai_compatible_chat(
    *,
    base_url: str | None,
    api_key: str,
    model_code: str,
    timeout_seconds: int = 15,
) -> tuple[bool, str, int]:
    return ping_model_connectivity(
        provider_code="connectivity_test",
        provider_kind="openai_compatible",
        transport_kind="openai_compatible",
        endpoint_type="chat_completions",
        base_url=base_url,
        api_key=api_key,
        model_code=model_code,
        timeout_seconds=timeout_seconds,
        extra_config={},
    )
