from __future__ import annotations

import json
import re
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from typing import Literal
from typing import TypeVar

from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.core.config import settings

T = TypeVar("T", bound=BaseModel)
LLMTask = Literal[
    "default",
    "extract",
    "simulation_plan",
    "simulation_reflection",
    "simulation_decision",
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
    }
    return mapping.get(task) or settings.llm_model


@lru_cache(maxsize=16)
def _get_llm(task: LLMTask) -> ChatOpenAI | None:
    model_name = _resolve_model_for_task(task)
    if not settings.llm_api_key or not model_name:
        return None

    kwargs: dict = {
        "model": model_name,
        "api_key": settings.llm_api_key,
        "temperature": 0,
        "timeout": settings.llm_timeout_seconds,
        "max_retries": settings.llm_max_retries,
    }
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url
    return ChatOpenAI(**kwargs)


def get_agent_llm(task: LLMTask = "default") -> ChatOpenAI | None:
    return _get_llm(task)


def invoke_structured_json(model_cls: type[T], prompt: str, *, task: LLMTask = "default") -> T:
    return invoke_structured_json_with_raw(model_cls, prompt, task=task).parsed


def invoke_structured_json_with_raw(
    model_cls: type[T],
    prompt: str,
    *,
    task: LLMTask = "default",
) -> StructuredLLMResult:
    llm = get_agent_llm(task)
    if llm is None:
        raise RuntimeError("llm_not_configured")

    cache_key = _build_cache_key(task=task, model_name=_resolve_model_for_task(task), prompt=prompt)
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


def build_provider_metadata(task: LLMTask) -> dict[str, str | None]:
    return {
        "provider": settings.llm_provider_name,
        "model": _resolve_model_for_task(task),
        "task": task,
    }


def _extract_json_text(content: str) -> str:
    fenced_match = re.search(r"```json\s*(\{.*?\}|\[.*?\])\s*```", content, re.DOTALL)
    if fenced_match:
        return fenced_match.group(1)

    bracket_match = re.search(r"(\{.*\}|\[.*\])", content, re.DOTALL)
    if bracket_match:
        return bracket_match.group(1)

    raise ValueError("no_json_found_in_llm_response")


def _build_cache_key(*, task: LLMTask, model_name: str | None, prompt: str) -> str:
    digest = sha256(prompt.encode("utf-8")).hexdigest()
    return f"{task}:{model_name or 'none'}:{digest}"


def _remember_structured_result(cache_key: str, raw_content: str, raw_json_text: str) -> None:
    _STRUCTURED_RESULT_CACHE[cache_key] = (raw_content, raw_json_text)
    _STRUCTURED_RESULT_CACHE.move_to_end(cache_key)
    while len(_STRUCTURED_RESULT_CACHE) > _STRUCTURED_RESULT_CACHE_LIMIT:
        _STRUCTURED_RESULT_CACHE.popitem(last=False)
