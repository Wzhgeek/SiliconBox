from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import TypeVar

from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.core.config import settings

T = TypeVar("T", bound=BaseModel)


@dataclass(slots=True)
class StructuredLLMResult:
    parsed: BaseModel
    raw_content: str
    raw_json_text: str


@lru_cache
def get_agent_llm() -> ChatOpenAI | None:
    if not settings.llm_api_key or not settings.llm_model:
        return None

    kwargs: dict = {
        "model": settings.llm_model,
        "api_key": settings.llm_api_key,
        "temperature": 0,
        "timeout": 20,
        "max_retries": 1,
    }
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url
    return ChatOpenAI(**kwargs)


def invoke_structured_json(model_cls: type[T], prompt: str) -> T:
    return invoke_structured_json_with_raw(model_cls, prompt).parsed


def invoke_structured_json_with_raw(model_cls: type[T], prompt: str) -> StructuredLLMResult:
    llm = get_agent_llm()
    if llm is None:
        raise RuntimeError("llm_not_configured")

    response = llm.invoke(prompt)
    content = response.content if isinstance(response.content, str) else str(response.content)
    json_text = _extract_json_text(content)
    parsed = model_cls.model_validate(json.loads(json_text))
    return StructuredLLMResult(parsed=parsed, raw_content=content, raw_json_text=json_text)


def _extract_json_text(content: str) -> str:
    fenced_match = re.search(r"```json\s*(\{.*?\}|\[.*?\])\s*```", content, re.DOTALL)
    if fenced_match:
        return fenced_match.group(1)

    bracket_match = re.search(r"(\{.*\}|\[.*\])", content, re.DOTALL)
    if bracket_match:
        return bracket_match.group(1)

    raise ValueError("no_json_found_in_llm_response")
