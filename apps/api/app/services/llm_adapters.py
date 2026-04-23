from __future__ import annotations

import json
from dataclasses import dataclass
from dataclasses import field
from typing import Any
from urllib.error import HTTPError
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.parse import urljoin
from urllib.request import Request
from urllib.request import urlopen


@dataclass(frozen=True, slots=True)
class AdapterRouteConfig:
    provider_code: str
    provider_kind: str
    transport_kind: str
    endpoint_type: str
    base_url: str | None
    api_key: str | None
    model: str
    timeout_seconds: int = 20
    max_retries: int = 1
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DiscoveredModel:
    model_code: str
    display_name: str
    model_family: str | None = None
    context_window: int | None = None
    capabilities_json: dict[str, Any] = field(default_factory=dict)
    pricing_json: dict[str, Any] = field(default_factory=dict)
    source_meta_json: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AdapterResponse:
    content: str
    usage: dict[str, Any]
    raw_json: dict[str, Any] | None
    provider_code: str
    model_code: str
    adapter_name: str


def _json_body(payload: dict[str, Any] | None) -> bytes | None:
    if payload is None:
        return None
    return json.dumps(payload).encode("utf-8")


def _http_json(
    *,
    method: str,
    url: str,
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout_seconds: int = 20,
) -> dict[str, Any]:
    req = Request(
        url,
        method=method.upper(),
        data=_json_body(payload),
        headers=headers or {},
    )
    try:
        with urlopen(req, timeout=timeout_seconds) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTPError {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"URLError: {exc}") from exc
    except TimeoutError as exc:
        raise RuntimeError("TimeoutError: request timed out") from exc
    if not raw.strip():
        return {}
    try:
        payload_obj = json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"InvalidJSONResponse: {raw[:200]}") from exc
    if not isinstance(payload_obj, dict):
        return {"data": payload_obj}
    return payload_obj


def _safe_int(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except Exception:
        return None


def _content_from_openai_message(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
                elif isinstance(block.get("content"), str):
                    parts.append(str(block["content"]))
        return "".join(parts)
    return str(content or "")


class BaseLLMAdapter:
    name = "base"

    def list_models(self, config: AdapterRouteConfig) -> list[DiscoveredModel]:
        return []

    def invoke(self, prompt: str, config: AdapterRouteConfig) -> AdapterResponse:  # pragma: no cover - interface
        raise NotImplementedError

    def stream(self, prompt: str, config: AdapterRouteConfig):
        # Fallback to non-stream invocation for adapters without stream support.
        resp = self.invoke(prompt, config)
        if resp.content:
            yield resp.content


class OpenAICompatibleAdapter(BaseLLMAdapter):
    name = "openai_compatible"

    def _base(self, config: AdapterRouteConfig) -> str:
        return (config.base_url or "https://api.openai.com/v1").rstrip("/") + "/"

    def _headers(self, config: AdapterRouteConfig) -> dict[str, str]:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if config.api_key:
            headers["Authorization"] = f"Bearer {config.api_key}"
        return headers

    def list_models(self, config: AdapterRouteConfig) -> list[DiscoveredModel]:
        payload = _http_json(
            method="GET",
            url=urljoin(self._base(config), "models"),
            headers=self._headers(config),
            timeout_seconds=min(max(config.timeout_seconds, 3), 20),
        )
        data = payload.get("data")
        if not isinstance(data, list):
            return []
        items: list[DiscoveredModel] = []
        for row in data:
            if not isinstance(row, dict):
                continue
            mid = str(row.get("id") or row.get("model") or row.get("name") or "").strip()
            if not mid:
                continue
            display_name = str(row.get("display_name") or row.get("name") or mid)
            items.append(
                DiscoveredModel(
                    model_code=mid,
                    display_name=display_name,
                    model_family=str(row.get("owned_by") or row.get("family") or "") or None,
                    context_window=_safe_int(row.get("context_window") or row.get("max_context_tokens")),
                    capabilities_json={"raw": row},
                )
            )
        return items

    def invoke(self, prompt: str, config: AdapterRouteConfig) -> AdapterResponse:
        payload = _http_json(
            method="POST",
            url=urljoin(self._base(config), "chat/completions"),
            headers=self._headers(config),
            payload={
                "model": config.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
                "stream": False,
            },
            timeout_seconds=config.timeout_seconds,
        )
        choices = payload.get("choices") if isinstance(payload, dict) else None
        message = choices[0].get("message") if isinstance(choices, list) and choices else {}
        content = _content_from_openai_message((message or {}).get("content"))
        usage = payload.get("usage") if isinstance(payload, dict) else {}
        if not isinstance(usage, dict):
            usage = {}
        return AdapterResponse(
            content=content,
            usage=usage,
            raw_json=payload,
            provider_code=config.provider_code,
            model_code=config.model,
            adapter_name=self.name,
        )

    def stream(self, prompt: str, config: AdapterRouteConfig):
        req = Request(
            url=urljoin(self._base(config), "chat/completions"),
            method="POST",
            data=_json_body(
                {
                    "model": config.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                    "stream": True,
                }
            ),
            headers=self._headers(config),
        )
        try:
            with urlopen(req, timeout=config.timeout_seconds) as resp:
                for raw in resp:
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    payload = line.removeprefix("data:").strip()
                    if not payload or payload == "[DONE]":
                        continue
                    try:
                        obj = json.loads(payload)
                    except Exception:
                        continue
                    choices = obj.get("choices")
                    if not isinstance(choices, list) or not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    piece = _content_from_openai_message(delta.get("content"))
                    if piece:
                        yield piece
        except Exception:
            # Stream fallback to one-shot when streaming is unsupported on proxy endpoints.
            resp = self.invoke(prompt, config)
            if resp.content:
                yield resp.content


class AnthropicAdapter(BaseLLMAdapter):
    name = "anthropic"

    def _base(self, config: AdapterRouteConfig) -> str:
        return (config.base_url or "https://api.anthropic.com/v1").rstrip("/") + "/"

    def _headers(self, config: AdapterRouteConfig) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-api-key": str(config.api_key or ""),
            "anthropic-version": "2023-06-01",
        }

    def list_models(self, config: AdapterRouteConfig) -> list[DiscoveredModel]:
        payload = _http_json(
            method="GET",
            url=urljoin(self._base(config), "models"),
            headers=self._headers(config),
            timeout_seconds=min(max(config.timeout_seconds, 3), 20),
        )
        data = payload.get("data")
        if not isinstance(data, list):
            return []
        items: list[DiscoveredModel] = []
        for row in data:
            if not isinstance(row, dict):
                continue
            mid = str(row.get("id") or "").strip()
            if not mid:
                continue
            display_name = str(row.get("display_name") or row.get("name") or mid)
            items.append(
                DiscoveredModel(
                    model_code=mid,
                    display_name=display_name,
                    model_family="anthropic",
                    context_window=_safe_int(row.get("context_window")),
                    capabilities_json={"raw": row},
                )
            )
        return items

    def invoke(self, prompt: str, config: AdapterRouteConfig) -> AdapterResponse:
        payload = _http_json(
            method="POST",
            url=urljoin(self._base(config), "messages"),
            headers=self._headers(config),
            payload={
                "model": config.model,
                "max_tokens": int(config.extra.get("max_tokens") or 2048),
                "temperature": 0,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout_seconds=config.timeout_seconds,
        )
        parts = payload.get("content")
        text_parts: list[str] = []
        if isinstance(parts, list):
            for part in parts:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    text_parts.append(part["text"])
        content = "".join(text_parts)
        usage = payload.get("usage") if isinstance(payload, dict) else {}
        if not isinstance(usage, dict):
            usage = {}
        usage = {
            "prompt_tokens": usage.get("input_tokens"),
            "completion_tokens": usage.get("output_tokens"),
            "total_tokens": (_safe_int(usage.get("input_tokens")) or 0) + (_safe_int(usage.get("output_tokens")) or 0),
        }
        return AdapterResponse(
            content=content,
            usage=usage,
            raw_json=payload,
            provider_code=config.provider_code,
            model_code=config.model,
            adapter_name=self.name,
        )


class GeminiAdapter(BaseLLMAdapter):
    name = "gemini"

    def _base(self, config: AdapterRouteConfig) -> str:
        return (config.base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/") + "/"

    def _with_key(self, url: str, key: str | None) -> str:
        if not key:
            return url
        sep = "&" if "?" in url else "?"
        return f"{url}{sep}{urlencode({'key': key})}"

    def list_models(self, config: AdapterRouteConfig) -> list[DiscoveredModel]:
        payload = _http_json(
            method="GET",
            url=self._with_key(urljoin(self._base(config), "models"), config.api_key),
            headers={"Accept": "application/json"},
            timeout_seconds=min(max(config.timeout_seconds, 3), 20),
        )
        models = payload.get("models")
        if not isinstance(models, list):
            return []
        items: list[DiscoveredModel] = []
        for row in models:
            if not isinstance(row, dict):
                continue
            name = str(row.get("name") or "").strip()
            if not name:
                continue
            code = name.split("/")[-1]
            items.append(
                DiscoveredModel(
                    model_code=code,
                    display_name=str(row.get("displayName") or code),
                    model_family="gemini",
                    context_window=_safe_int(row.get("inputTokenLimit")),
                    capabilities_json={"raw": row},
                )
            )
        return items

    def invoke(self, prompt: str, config: AdapterRouteConfig) -> AdapterResponse:
        endpoint = f"models/{config.model}:generateContent"
        payload = _http_json(
            method="POST",
            url=self._with_key(urljoin(self._base(config), endpoint), config.api_key),
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            payload={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0},
            },
            timeout_seconds=config.timeout_seconds,
        )
        candidates = payload.get("candidates")
        text_parts: list[str] = []
        if isinstance(candidates, list) and candidates:
            content = (candidates[0] or {}).get("content")
            parts = (content or {}).get("parts") if isinstance(content, dict) else None
            if isinstance(parts, list):
                for part in parts:
                    if isinstance(part, dict) and isinstance(part.get("text"), str):
                        text_parts.append(part["text"])
        usage = payload.get("usageMetadata") or {}
        if not isinstance(usage, dict):
            usage = {}
        usage = {
            "prompt_tokens": usage.get("promptTokenCount"),
            "completion_tokens": usage.get("candidatesTokenCount"),
            "total_tokens": usage.get("totalTokenCount"),
        }
        return AdapterResponse(
            content="".join(text_parts),
            usage=usage,
            raw_json=payload,
            provider_code=config.provider_code,
            model_code=config.model,
            adapter_name=self.name,
        )


class AzureOpenAIAdapter(BaseLLMAdapter):
    name = "azure_openai"

    def _base(self, config: AdapterRouteConfig) -> str:
        base = (config.base_url or "").rstrip("/")
        if not base:
            raise RuntimeError("azure_openai requires base_url")
        return base + "/"

    def _api_version(self, config: AdapterRouteConfig) -> str:
        v = str(config.extra.get("api_version") or "").strip()
        if v:
            return v
        return "2024-02-01"

    def invoke(self, prompt: str, config: AdapterRouteConfig) -> AdapterResponse:
        endpoint = f"openai/deployments/{config.model}/chat/completions?api-version={self._api_version(config)}"
        payload = _http_json(
            method="POST",
            url=urljoin(self._base(config), endpoint),
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "api-key": str(config.api_key or ""),
            },
            payload={
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
            },
            timeout_seconds=config.timeout_seconds,
        )
        choices = payload.get("choices") if isinstance(payload, dict) else None
        message = choices[0].get("message") if isinstance(choices, list) and choices else {}
        content = _content_from_openai_message((message or {}).get("content"))
        usage = payload.get("usage") if isinstance(payload, dict) else {}
        if not isinstance(usage, dict):
            usage = {}
        return AdapterResponse(
            content=content,
            usage=usage,
            raw_json=payload,
            provider_code=config.provider_code,
            model_code=config.model,
            adapter_name=self.name,
        )


class OllamaAdapter(BaseLLMAdapter):
    name = "ollama"

    def _base(self, config: AdapterRouteConfig) -> str:
        return (config.base_url or "http://127.0.0.1:11434").rstrip("/") + "/"

    def list_models(self, config: AdapterRouteConfig) -> list[DiscoveredModel]:
        payload = _http_json(
            method="GET",
            url=urljoin(self._base(config), "api/tags"),
            headers={"Accept": "application/json"},
            timeout_seconds=min(max(config.timeout_seconds, 3), 20),
        )
        models = payload.get("models")
        if not isinstance(models, list):
            return []
        items: list[DiscoveredModel] = []
        for row in models:
            if not isinstance(row, dict):
                continue
            name = str(row.get("name") or row.get("model") or "").strip()
            if not name:
                continue
            items.append(
                DiscoveredModel(
                    model_code=name,
                    display_name=name,
                    model_family="ollama",
                    context_window=None,
                    capabilities_json={"raw": row},
                )
            )
        return items

    def invoke(self, prompt: str, config: AdapterRouteConfig) -> AdapterResponse:
        payload = _http_json(
            method="POST",
            url=urljoin(self._base(config), "api/generate"),
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            payload={
                "model": config.model,
                "prompt": prompt,
                "stream": False,
            },
            timeout_seconds=config.timeout_seconds,
        )
        return AdapterResponse(
            content=str(payload.get("response") or ""),
            usage={},
            raw_json=payload,
            provider_code=config.provider_code,
            model_code=config.model,
            adapter_name=self.name,
        )


_ADAPTERS: dict[str, BaseLLMAdapter] = {
    "openai_compatible": OpenAICompatibleAdapter(),
    "openai-compatible": OpenAICompatibleAdapter(),
    "anthropic": AnthropicAdapter(),
    "gemini": GeminiAdapter(),
    "azure_openai": AzureOpenAIAdapter(),
    "azure-openai": AzureOpenAIAdapter(),
    "ollama": OllamaAdapter(),
}


def get_adapter_for_transport(transport_kind: str | None, provider_kind: str | None) -> BaseLLMAdapter:
    tk = str(transport_kind or "").strip().lower()
    pk = str(provider_kind or "").strip().lower()
    if tk and tk in _ADAPTERS:
        return _ADAPTERS[tk]
    if pk in _ADAPTERS:
        return _ADAPTERS[pk]
    return _ADAPTERS["openai_compatible"]
