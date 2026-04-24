from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.llm import LLMModel
from app.models.llm import LLMModelCatalog
from app.models.llm import LLMProvider
from app.models.llm import LLMRoutingCandidate
from app.models.llm import LLMRoutingPolicy
from app.repositories.llm import create_llm_model
from app.repositories.llm import create_llm_model_catalog
from app.repositories.llm import create_llm_provider
from app.repositories.llm import create_llm_routing_candidate
from app.repositories.llm import create_llm_routing_policy
from app.repositories.llm import delete_llm_model
from app.repositories.llm import delete_llm_model_catalog
from app.repositories.llm import delete_llm_provider
from app.repositories.llm import delete_llm_routing_candidate
from app.repositories.llm import delete_llm_routing_policy
from app.repositories.llm import get_llm_model
from app.repositories.llm import get_llm_model_by_code
from app.repositories.llm import get_llm_model_catalog
from app.repositories.llm import get_llm_model_catalog_by_provider_and_code
from app.repositories.llm import get_llm_provider
from app.repositories.llm import get_llm_provider_by_code
from app.repositories.llm import get_llm_routing_candidate
from app.repositories.llm import get_llm_routing_policy
from app.repositories.llm import get_llm_routing_policy_by_code
from app.repositories.llm import list_llm_model_catalog
from app.repositories.llm import list_llm_models
from app.repositories.llm import list_llm_models_by_provider_id
from app.repositories.llm import list_llm_providers
from app.repositories.llm import list_llm_routing_candidates
from app.repositories.llm import list_llm_routing_policies
from app.repositories.llm import update_llm_model
from app.repositories.llm import update_llm_model_catalog
from app.repositories.llm import update_llm_provider
from app.repositories.llm import update_llm_routing_candidate
from app.repositories.llm import update_llm_routing_policy
from app.services.llm_adapters import AdapterRouteConfig
from app.services.llm_adapters import DiscoveredModel
from app.services.llm_adapters import get_adapter_for_transport

logger = logging.getLogger(__name__)

DEFAULT_MODE = "balanced"
ACTION_ROUTE = "route"
ACTION_INHERIT = "inherit"
ACTION_DENY = "deny"
SUPPORTED_ACTIONS = {ACTION_ROUTE, ACTION_INHERIT, ACTION_DENY}

_ENV_LLM_MODEL_FIELD_NAMES = (
    "llm_model",
    "llm_fast_model",
    "llm_reasoning_model",
    "llm_extract_model",
    "llm_timeline_model",
    "llm_agent_init_model",
    "llm_simulation_model",
    "llm_reflection_model",
    "llm_graph_judge_model",
    "llm_report_model",
    "llm_chat_model",
    "llm_dialogue_model",
)


def collect_env_declared_model_codes() -> set[str]:
    """与当前 .env / Settings 中声明的模型 code 并集，用于豆包/火山合并供应商启动时删库中多余行。"""
    s: set[str] = set()
    for name in _ENV_LLM_MODEL_FIELD_NAMES:
        v = _strip_opt(getattr(settings, name, None))
        if v:
            s.add(v)
    for entry in (settings.llm_providers_json or {}).values():
        if isinstance(entry, dict):
            m = _strip_opt(entry.get("model"))
            if m:
                s.add(m)
    return s


def _effective_model_endpoint(
    provider: LLMProvider | None,
    model: LLMModel | None,
    *,
    settings_base_url: str | None = None,
    settings_api_key: str | None = None,
) -> tuple[str | None, str | None, str]:
    """模型可覆盖 base_url / api_key，否则继承供应商，再无则回退到 Settings。"""
    p_url = provider.base_url if provider else None
    p_key = provider.api_key if provider else None
    m_url = (model.base_url or None) if model else None
    m_key = (model.api_key or None) if model else None
    eff_url = m_url if m_url is not None and str(m_url).strip() else p_url
    if eff_url is None or not str(eff_url).strip():
        eff_url = settings_base_url
    eff_key = m_key
    if eff_key is not None and str(eff_key).strip() == "":
        eff_key = None
    if eff_key is None:
        eff_key = p_key
    if eff_key is None or (isinstance(eff_key, str) and not str(eff_key).strip()):
        eff_key = settings_api_key
    et = (provider.endpoint_type if provider else None) or "chat_completions"
    return (eff_url, eff_key, str(et))


def _strip_opt(val: object) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _parse_action(value: object | None) -> str:
    action = str(value or ACTION_ROUTE).strip().lower()
    if action not in SUPPORTED_ACTIONS:
        return ACTION_ROUTE
    return action


def _api_key_required(transport_kind: str) -> bool:
    tk = str(transport_kind or "").strip().lower()
    return tk not in {"ollama"}


def _merge_existing_provider_bootstrap_credentials(provider: LLMProvider, payload: dict) -> None:
    """Avoid wiping DB-persisted API keys when .env / LLM_PROVIDERS_JSON omits secrets on startup."""
    ui_managed = (provider.config_json or {}).get("key_managed_by") == "ui"
    incoming_key = _strip_opt(payload.get("api_key"))
    incoming_url = _strip_opt(payload.get("base_url"))
    sk = _strip_opt(settings.llm_api_key)
    su = _strip_opt(settings.llm_base_url)

    if ui_managed:
        if incoming_url is not None:
            provider.base_url = incoming_url
        elif _strip_opt(provider.base_url) is None and su is not None:
            provider.base_url = su
        return

    if incoming_key is not None:
        provider.api_key = incoming_key
    elif _strip_opt(provider.api_key) is None and sk is not None:
        provider.api_key = sk

    if incoming_url is not None:
        provider.base_url = incoming_url
    elif _strip_opt(provider.base_url) is None and su is not None:
        provider.base_url = su


@dataclass(frozen=True, slots=True)
class ResolvedRouteCandidate:
    source: str
    provider_name: str
    provider_kind: str
    transport_kind: str
    endpoint_type: str
    base_url: str | None
    api_key: str | None
    model_code: str | None
    timeout_seconds: int
    max_retries: int
    policy_code: str | None = None
    policy_id: uuid.UUID | None = None
    candidate_id: uuid.UUID | None = None
    order_no: int = 1


@dataclass(frozen=True, slots=True)
class ResolvedRoute:
    source: str
    action_type: str
    provider: LLMProvider | None
    model: LLMModel | None
    policy: LLMRoutingPolicy | None
    provider_name: str
    provider_kind: str
    transport_kind: str
    endpoint_type: str
    base_url: str | None
    api_key: str | None
    model_code: str | None
    timeout_seconds: int
    max_retries: int
    candidates: list[ResolvedRouteCandidate]


class LLMRegistryService:
    def __init__(self, db: Session):
        self.db = db

    def bootstrap_from_settings(self) -> None:
        provider_entries = settings.llm_providers_json or {}
        if not provider_entries:
            provider_entries = {
                settings.llm_provider_name: {
                    "provider_kind": settings.llm_provider_name,
                    "transport_kind": settings.llm_provider_name,
                    "base_url": settings.llm_base_url,
                    "api_key": settings.llm_api_key,
                    "model": settings.llm_model,
                }
            }

        volc_aliases = {"primary", "fast", "long_context", "reasoning"}
        alias_payloads = {k: v for k, v in provider_entries.items() if k in volc_aliases}
        alias_base_urls = {str(v.get("base_url") or settings.llm_base_url or "") for v in alias_payloads.values()}
        alias_api_keys = {str(v.get("api_key") or settings.llm_api_key or "") for v in alias_payloads.values()}

        alias_to_real_provider: dict[str, str] = {}
        normalized_entries = dict(provider_entries)
        if alias_payloads and len(alias_base_urls) == 1 and len(alias_api_keys) == 1:
            base_url = next(iter(alias_base_urls))
            api_key = next(iter(alias_api_keys))
            normalized_entries = {k: v for k, v in normalized_entries.items() if k not in volc_aliases}
            normalized_entries["volcengine"] = {
                "display_name": "豆包",
                "provider_kind": "openai_compatible",
                "transport_kind": "openai_compatible",
                "endpoint_type": "chat_completions",
                "base_url": base_url,
                "api_key": api_key,
                "enabled": True,
                "bootstrap_aliases": sorted(list(alias_payloads.keys())),
            }
            for alias in volc_aliases:
                if alias in provider_entries:
                    alias_to_real_provider[alias] = "volcengine"

        created_provider_ids: dict[str, uuid.UUID] = {}
        for provider_code, payload in normalized_entries.items():
            provider = get_llm_provider_by_code(self.db, provider_code)
            display_name = str(payload.get("display_name") or provider_code.replace("_", " ").title())
            provider_kind = str(payload.get("provider_kind") or settings.llm_provider_name)
            transport_kind = str(payload.get("transport_kind") or provider_kind or "openai_compatible")
            endpoint_type = str(payload.get("endpoint_type") or "chat_completions")
            if provider is None:
                p_key = _strip_opt(payload.get("api_key"))
                p_url = _strip_opt(payload.get("base_url"))
                sk = _strip_opt(settings.llm_api_key)
                su = _strip_opt(settings.llm_base_url)
                provider = create_llm_provider(
                    self.db,
                    LLMProvider(
                        id=uuid.uuid4(),
                        provider_code=provider_code,
                        display_name=display_name,
                        provider_kind=provider_kind,
                        transport_kind=transport_kind,
                        endpoint_type=endpoint_type,
                        base_url=p_url if p_url is not None else su,
                        api_key=p_key if p_key is not None else sk,
                        enabled=bool(payload.get("enabled", True)),
                        health_status="unknown",
                        config_json={
                            "bootstrap_source": "env",
                            **{
                                k: v
                                for k, v in payload.items()
                                if k
                                not in {
                                    "provider_kind",
                                    "transport_kind",
                                    "endpoint_type",
                                    "base_url",
                                    "api_key",
                                    "model",
                                    "enabled",
                                    "display_name",
                                }
                            },
                        },
                    ),
                )
            else:
                if (not provider.display_name) or (
                    (provider.config_json or {}).get("bootstrap_source") == "env" and provider.display_name in {"火山方舟", provider_code}
                ):
                    provider.display_name = display_name
                provider.provider_kind = provider_kind
                provider.transport_kind = transport_kind
                provider.endpoint_type = endpoint_type
                _merge_existing_provider_bootstrap_credentials(provider, payload)
                provider.enabled = bool(payload.get("enabled", provider.enabled))
                provider.config_json = {
                    **(provider.config_json or {}),
                    "bootstrap_source": "env",
                }
                provider = update_llm_provider(self.db, provider)
            created_provider_ids[provider_code] = provider.id

        deepseek_provider = get_llm_provider_by_code(self.db, "deepseek")
        if deepseek_provider is None:
            deepseek_provider = create_llm_provider(
                self.db,
                LLMProvider(
                    id=uuid.uuid4(),
                    provider_code="deepseek",
                    display_name="DeepSeek",
                    provider_kind="openai_compatible",
                    transport_kind="openai_compatible",
                    endpoint_type="chat_completions",
                    base_url="https://api.deepseek.com",
                    api_key="",
                    enabled=False,
                    health_status="unknown",
                    config_json={"bootstrap_source": "env", "placeholder": True},
                ),
            )
        if deepseek_provider is not None and deepseek_provider.enabled:
            created_provider_ids["deepseek"] = deepseek_provider.id

        # Ensure a local Ollama provider is always available for self-hosted deployment.
        ollama_provider = get_llm_provider_by_code(self.db, "ollama_local")
        if ollama_provider is None:
            ollama_provider = create_llm_provider(
                self.db,
                LLMProvider(
                    id=uuid.uuid4(),
                    provider_code="ollama_local",
                    display_name="Ollama (Local)",
                    provider_kind="ollama",
                    transport_kind="ollama",
                    endpoint_type="ollama_generate",
                    base_url="http://127.0.0.1:11434",
                    api_key="",
                    enabled=False,
                    health_status="unknown",
                    config_json={"bootstrap_source": "system", "placeholder": True},
                ),
            )
        else:
            changed = False
            if not (ollama_provider.transport_kind or "").strip():
                ollama_provider.transport_kind = "ollama"
                changed = True
            if not (ollama_provider.provider_kind or "").strip():
                ollama_provider.provider_kind = "ollama"
                changed = True
            if not (ollama_provider.endpoint_type or "").strip():
                ollama_provider.endpoint_type = "ollama_generate"
                changed = True
            if not (ollama_provider.base_url or "").strip():
                ollama_provider.base_url = "http://127.0.0.1:11434"
                changed = True
            if changed:
                ollama_provider = update_llm_provider(self.db, ollama_provider)

        for alias_code, real_code in alias_to_real_provider.items():
            alias_item = get_llm_provider_by_code(self.db, alias_code)
            if alias_item is not None and alias_item.enabled:
                alias_item.enabled = False
                alias_item.config_json = {
                    **(alias_item.config_json or {}),
                    "bootstrap_source": "env",
                    "deprecated": True,
                    "real_provider": real_code,
                }
                update_llm_provider(self.db, alias_item)
            if real_code in created_provider_ids:
                created_provider_ids[alias_code] = created_provider_ids[real_code]

        task_provider_map = settings.llm_task_provider_map_json or {"default": settings.llm_provider_name}
        model_bootstrap_entries: dict[str, dict] = {}

        deepseek_available = "deepseek" in created_provider_ids
        if deepseek_available:
            model_bootstrap_entries.setdefault(
                "deepseek-chat",
                {"provider_code": "deepseek", "display_name": "DeepSeek · Chat", "model_family": "chat"},
            )
            model_bootstrap_entries.setdefault(
                "deepseek-reasoner",
                {"provider_code": "deepseek", "display_name": "DeepSeek · Reasoner", "model_family": "reasoning"},
            )

            def _deepseek_model_for_task(task_type: str) -> str:
                if task_type in {"report_chat", "graph_judge"}:
                    return "deepseek-reasoner"
                return "deepseek-chat"
        else:

            def _deepseek_model_for_task(task_type: str) -> str:
                return self._resolve_env_model_for_task(task_type) or ""

        for task_type, provider_code in task_provider_map.items():
            if deepseek_available:
                real_provider_code = "deepseek"
                model_code = _deepseek_model_for_task(task_type)
            else:
                real_provider_code = alias_to_real_provider.get(provider_code, provider_code)
                model_code = self._resolve_env_model_for_task(task_type)
            if not model_code:
                continue
            provider_display = str(
                (normalized_entries.get(real_provider_code) or {}).get("display_name")
                or real_provider_code.replace("_", " ").title()
            )
            model_bootstrap_entries.setdefault(
                model_code,
                {
                    "provider_code": real_provider_code,
                    "display_name": f"{provider_display} · {task_type}",
                    "model_family": task_type,
                },
            )

        created_model_ids: dict[str, uuid.UUID] = {}
        for model_code, payload in model_bootstrap_entries.items():
            model = get_llm_model_by_code(self.db, model_code)
            provider_id = created_provider_ids.get(payload["provider_code"])
            if model is None:
                model = create_llm_model(
                    self.db,
                    LLMModel(
                        id=uuid.uuid4(),
                        provider_id=provider_id,
                        model_code=model_code,
                        display_name=payload["display_name"],
                        model_family=payload.get("model_family"),
                        context_window=payload.get("context_window"),
                        upstream_model_id=model_code,
                        enabled=True,
                        capabilities_json=payload.get("capabilities_json") or {},
                        tags_json=[],
                        config_json={"bootstrap_source": "env"},
                    ),
                )
            else:
                if provider_id:
                    model.provider_id = provider_id
                if (not model.display_name) or (model.display_name == model.model_code):
                    model.display_name = payload["display_name"]
                model.model_family = payload.get("model_family") or model.model_family
                model.context_window = model.context_window or payload.get("context_window")
                model.upstream_model_id = model.upstream_model_id or model.model_code
                model.config_json = {**(model.config_json or {}), "bootstrap_source": "env"}
                model = update_llm_model(self.db, model)
            created_model_ids[model_code] = model.id
            if provider_id:
                self._upsert_model_catalog_from_bootstrap(
                    provider_id=provider_id,
                    model_code=model_code,
                    display_name=model.display_name,
                    model_family=model.model_family,
                )

        for task_type, provider_code in task_provider_map.items():
            if deepseek_available:
                provider_code = "deepseek"
                model_code = _deepseek_model_for_task(task_type)
            else:
                provider_code = alias_to_real_provider.get(provider_code, provider_code)
                model_code = self._resolve_env_model_for_task(task_type)
            policy_code = f"env-{DEFAULT_MODE}-{task_type}"
            item = get_llm_routing_policy_by_code(self.db, policy_code)
            provider_id = created_provider_ids.get(provider_code)
            model_id = created_model_ids.get(model_code) if model_code else None
            if item is None:
                create_llm_routing_policy(
                    self.db,
                    LLMRoutingPolicy(
                        id=uuid.uuid4(),
                        policy_code=policy_code,
                        name=f"Env {task_type} {DEFAULT_MODE}",
                        task_type=task_type,
                        mode=DEFAULT_MODE,
                        project_id=None,
                        provider_id=provider_id,
                        model_id=model_id,
                        enabled=True,
                        priority=100,
                        config_json={"bootstrap_source": "env", "action_type": ACTION_ROUTE},
                    ),
                )
            else:
                item.provider_id = provider_id or item.provider_id
                item.model_id = model_id or item.model_id
                item.enabled = True
                item.config_json = {**(item.config_json or {}), "bootstrap_source": "env", "action_type": _policy_action_type(item)}
                update_llm_routing_policy(self.db, item)

        self._prune_volcengine_models_not_in_env_allowlist()

    def _prune_volcengine_models_not_in_env_allowlist(self) -> None:
        """豆包/火山（合并为 volcengine）下仅保留 .env 声明过的 endpoint 模型，删库中多余行，避免走失效的残留配置。"""
        allow = collect_env_declared_model_codes()
        if not allow:
            return
        prov = get_llm_provider_by_code(self.db, "volcengine")
        if prov is None:
            return
        for m in list_llm_models_by_provider_id(self.db, prov.id):
            if m.model_code in allow:
                continue
            delete_llm_model(self.db, m)
        for cat in list_llm_model_catalog(self.db, provider_id=prov.id):
            if cat.model_code in allow:
                continue
            delete_llm_model_catalog(self.db, cat)

    def _upsert_model_catalog_from_bootstrap(
        self,
        *,
        provider_id: uuid.UUID,
        model_code: str,
        display_name: str,
        model_family: str | None,
    ) -> None:
        item = get_llm_model_catalog_by_provider_and_code(self.db, provider_id=provider_id, model_code=model_code)
        if item is None:
            create_llm_model_catalog(
                self.db,
                LLMModelCatalog(
                    id=uuid.uuid4(),
                    provider_id=provider_id,
                    model_code=model_code,
                    display_name=display_name,
                    model_family=model_family,
                    context_window=None,
                    enabled=True,
                    capabilities_json={},
                    pricing_json={},
                    source_meta_json={"bootstrap_source": "env"},
                ),
            )
        else:
            changed = False
            if item.display_name != display_name:
                item.display_name = display_name
                changed = True
            if model_family and item.model_family != model_family:
                item.model_family = model_family
                changed = True
            if changed:
                update_llm_model_catalog(self.db, item)

    def list_providers(self) -> list[LLMProvider]:
        return list_llm_providers(self.db)

    def get_provider(self, provider_id: uuid.UUID) -> LLMProvider | None:
        return get_llm_provider(self.db, provider_id)

    def create_provider(self, payload) -> LLMProvider:
        cfg = {**(payload.config_json or {}), "key_managed_by": "ui"}
        return create_llm_provider(
            self.db,
            LLMProvider(
                id=uuid.uuid4(),
                provider_code=payload.provider_code,
                display_name=payload.display_name,
                provider_kind=payload.provider_kind,
                transport_kind=getattr(payload, "transport_kind", None) or payload.provider_kind,
                endpoint_type=getattr(payload, "endpoint_type", None) or "chat_completions",
                base_url=payload.base_url,
                api_key=payload.api_key,
                enabled=payload.enabled,
                health_status="unknown",
                config_json=cfg,
            ),
        )

    def update_provider(self, provider_id: uuid.UUID, payload) -> LLMProvider:
        item = get_llm_provider(self.db, provider_id)
        if item is None:
            raise ValueError("llm provider not found")
        was_enabled = bool(item.enabled)
        for field in (
            "display_name",
            "provider_kind",
            "transport_kind",
            "endpoint_type",
            "base_url",
            "api_key",
            "enabled",
            "health_status",
            "config_json",
        ):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        item.config_json = {**(item.config_json or {}), "key_managed_by": "ui"}
        item = update_llm_provider(self.db, item)

        if was_enabled and not item.enabled:
            for m in list_llm_models_by_provider_id(self.db, item.id):
                if m.enabled:
                    m.enabled = False
                    update_llm_model(self.db, m)

        try:
            if item.provider_code == "deepseek" and item.enabled and not was_enabled:
                self._ensure_deepseek_models(provider_id=item.id)
        except Exception:
            logger.warning("Failed to bootstrap DeepSeek models for provider_id=%s", item.id)
        # Do not auto-discover models on provider edit:
        # many gateway providers (e.g. endpoint-per-model setups) cannot be inferred by /models.
        if item.enabled and not (item.health_status or "").strip():
            item.health_status = "unknown"
            item = update_llm_provider(self.db, item)
        return item

    def delete_provider(self, provider_id: uuid.UUID) -> None:
        item = get_llm_provider(self.db, provider_id)
        if item is None:
            raise ValueError("llm provider not found")
        delete_llm_provider(self.db, item)

    def list_models(self) -> list[LLMModel]:
        return list_llm_models(self.db)

    def get_model(self, model_id: uuid.UUID) -> LLMModel | None:
        return get_llm_model(self.db, model_id)

    def create_model(self, payload) -> LLMModel:
        if payload.enabled and payload.provider_id:
            parent = get_llm_provider(self.db, payload.provider_id)
            if parent is not None and not parent.enabled:
                raise ValueError("llm model cannot be enabled: provider is disabled")
        model = create_llm_model(
            self.db,
            LLMModel(
                id=uuid.uuid4(),
                provider_id=payload.provider_id,
                base_url=payload.base_url,
                api_key=payload.api_key,
                model_code=payload.model_code,
                display_name=payload.display_name,
                model_family=payload.model_family,
                context_window=payload.context_window,
                upstream_model_id=getattr(payload, "upstream_model_id", None) or payload.model_code,
                enabled=payload.enabled,
                capabilities_json=payload.capabilities_json,
                tags_json=getattr(payload, "tags_json", None) or [],
                config_json=payload.config_json,
            ),
        )
        if model.provider_id:
            self._upsert_model_catalog_from_bootstrap(
                provider_id=model.provider_id,
                model_code=model.model_code,
                display_name=model.display_name,
                model_family=model.model_family,
            )
        return model

    def update_model(self, model_id: uuid.UUID, payload) -> LLMModel:
        item = get_llm_model(self.db, model_id)
        if item is None:
            raise ValueError("llm model not found")
        data = payload.model_dump(exclude_unset=True) if hasattr(payload, "model_dump") else {}
        field_names = (
            "provider_id",
            "display_name",
            "base_url",
            "api_key",
            "model_family",
            "context_window",
            "upstream_model_id",
            "enabled",
            "capabilities_json",
            "tags_json",
            "config_json",
        )
        if not data:
            for field in field_names:
                value = getattr(payload, field, None)
                if value is not None:
                    data[field] = value
        for field in field_names:
            if field in data:
                setattr(item, field, data[field])
        if item.enabled and item.provider_id:
            parent = get_llm_provider(self.db, item.provider_id)
            if parent is not None and not parent.enabled:
                raise ValueError("llm model cannot be enabled: provider is disabled")
        item = update_llm_model(self.db, item)
        if item.provider_id:
            self._upsert_model_catalog_from_bootstrap(
                provider_id=item.provider_id,
                model_code=item.model_code,
                display_name=item.display_name,
                model_family=item.model_family,
            )
        return item

    def delete_model(self, model_id: uuid.UUID) -> None:
        item = get_llm_model(self.db, model_id)
        if item is None:
            raise ValueError("llm model not found")
        delete_llm_model(self.db, item)

    def list_model_catalog(self, *, provider_id: uuid.UUID | None = None) -> list[LLMModelCatalog]:
        return list_llm_model_catalog(self.db, provider_id=provider_id)

    def get_model_catalog(self, catalog_id: uuid.UUID) -> LLMModelCatalog | None:
        return get_llm_model_catalog(self.db, catalog_id)

    def delete_model_catalog(self, catalog_id: uuid.UUID) -> None:
        item = get_llm_model_catalog(self.db, catalog_id)
        if item is None:
            raise ValueError("llm model catalog not found")
        delete_llm_model_catalog(self.db, item)

    def discover_provider_models(
        self,
        *,
        provider_id: uuid.UUID,
        import_all: bool = True,
        overwrite_existing: bool = False,
        mark_new_enabled: bool = True,
        max_items: int = 200,
    ) -> dict:
        provider = get_llm_provider(self.db, provider_id)
        if provider is None:
            raise ValueError("llm provider not found")
        adapter = get_adapter_for_transport(provider.transport_kind, provider.provider_kind)
        discovered = adapter.list_models(
            AdapterRouteConfig(
                provider_code=provider.provider_code,
                provider_kind=provider.provider_kind,
                transport_kind=provider.transport_kind,
                endpoint_type=provider.endpoint_type,
                base_url=provider.base_url,
                api_key=provider.api_key,
                model="__discover__",
                timeout_seconds=int((provider.config_json or {}).get("timeout_seconds") or settings.llm_timeout_seconds),
                max_retries=0,
                extra=provider.config_json or {},
            )
        )
        discovered = discovered[: max(1, min(int(max_items), 1000))]
        imported = 0
        updated = 0
        model_rows: list[dict] = []
        for item in discovered:
            catalog = get_llm_model_catalog_by_provider_and_code(
                self.db,
                provider_id=provider.id,
                model_code=item.model_code,
            )
            if catalog is None:
                create_llm_model_catalog(
                    self.db,
                    LLMModelCatalog(
                        id=uuid.uuid4(),
                        provider_id=provider.id,
                        model_code=item.model_code,
                        display_name=item.display_name,
                        model_family=item.model_family,
                        context_window=item.context_window,
                        enabled=True,
                        capabilities_json=item.capabilities_json,
                        pricing_json=item.pricing_json,
                        source_meta_json=item.source_meta_json,
                    ),
                )
                imported += 1
            else:
                changed = False
                if overwrite_existing and catalog.display_name != item.display_name:
                    catalog.display_name = item.display_name
                    changed = True
                if item.model_family and catalog.model_family != item.model_family:
                    catalog.model_family = item.model_family
                    changed = True
                if item.context_window and catalog.context_window != item.context_window:
                    catalog.context_window = item.context_window
                    changed = True
                if item.capabilities_json and catalog.capabilities_json != item.capabilities_json:
                    catalog.capabilities_json = item.capabilities_json
                    changed = True
                if item.pricing_json and catalog.pricing_json != item.pricing_json:
                    catalog.pricing_json = item.pricing_json
                    changed = True
                if item.source_meta_json:
                    merged_meta = {**(catalog.source_meta_json or {}), **item.source_meta_json}
                    if merged_meta != (catalog.source_meta_json or {}):
                        catalog.source_meta_json = merged_meta
                        changed = True
                if changed:
                    update_llm_model_catalog(self.db, catalog)
                    updated += 1

            model_rows.append(
                {
                    "model_code": item.model_code,
                    "display_name": item.display_name,
                    "model_family": item.model_family,
                    "context_window": item.context_window,
                }
            )

            model = get_llm_model_by_code(self.db, item.model_code)
            if model is None:
                if not import_all:
                    continue
                create_llm_model(
                    self.db,
                    LLMModel(
                        id=uuid.uuid4(),
                        provider_id=provider.id,
                        model_code=item.model_code,
                        display_name=item.display_name,
                        model_family=item.model_family,
                        context_window=item.context_window,
                        upstream_model_id=item.model_code,
                        enabled=mark_new_enabled,
                        capabilities_json=item.capabilities_json or {},
                        tags_json=[],
                        config_json={
                            "discovered_from_provider_id": str(provider.id),
                            "upstream_display_name": item.display_name,
                            **(item.source_meta_json or {}),
                        },
                    ),
                )
                imported += 1
            else:
                changed = False
                if import_all and overwrite_existing:
                    if model.provider_id != provider.id:
                        model.provider_id = provider.id
                        changed = True
                    if model.display_name != item.display_name:
                        model.display_name = item.display_name
                        changed = True
                elif model.display_name == model.model_code and model.display_name != item.display_name:
                    # 未手工改名时，用上游展示名替换纯 code 名称。
                    model.display_name = item.display_name
                    changed = True

                if item.model_family and model.model_family != item.model_family:
                    model.model_family = item.model_family
                    changed = True
                if item.context_window and model.context_window != item.context_window:
                    model.context_window = item.context_window
                    changed = True
                if model.upstream_model_id != item.model_code:
                    model.upstream_model_id = item.model_code
                    changed = True
                if item.capabilities_json and model.capabilities_json != item.capabilities_json:
                    model.capabilities_json = item.capabilities_json
                    changed = True
                merged_cfg = {
                    **(model.config_json or {}),
                    "upstream_display_name": item.display_name,
                    **(item.source_meta_json or {}),
                }
                if merged_cfg != (model.config_json or {}):
                    model.config_json = merged_cfg
                    changed = True
                if changed:
                    update_llm_model(self.db, model)
                    updated += 1

        return {
            "provider_id": provider.id,
            "provider_code": provider.provider_code,
            "discovered_total": len(discovered),
            "imported_count": imported,
            "updated_count": updated,
            "models": model_rows,
        }

    def _ensure_deepseek_models(self, *, provider_id: uuid.UUID) -> int:
        updated = 0
        for model_code, display_name, family in (
            ("deepseek-chat", "DeepSeek · Chat", "chat"),
            ("deepseek-reasoner", "DeepSeek · Reasoner", "reasoning"),
        ):
            item = get_llm_model_by_code(self.db, model_code)
            if item is None:
                create_llm_model(
                    self.db,
                    LLMModel(
                        id=uuid.uuid4(),
                        provider_id=provider_id,
                        model_code=model_code,
                        display_name=display_name,
                        model_family=family,
                        context_window=None,
                        upstream_model_id=model_code,
                        enabled=True,
                        capabilities_json={},
                        tags_json=[],
                        config_json={"bootstrap_source": "system"},
                    ),
                )
                updated += 1
            else:
                changed = False
                if item.provider_id != provider_id:
                    item.provider_id = provider_id
                    changed = True
                if not item.display_name or item.display_name == item.model_code:
                    item.display_name = display_name
                    changed = True
                if not item.model_family:
                    item.model_family = family
                    changed = True
                if not item.upstream_model_id:
                    item.upstream_model_id = model_code
                    changed = True
                if not item.enabled:
                    item.enabled = True
                    changed = True
                if changed:
                    update_llm_model(self.db, item)
                    updated += 1
        return updated

    def sync_upstream_model_names(self, *, provider_id: uuid.UUID) -> int:
        result = self.discover_provider_models(
            provider_id=provider_id,
            import_all=False,
            overwrite_existing=True,
            mark_new_enabled=False,
            max_items=200,
        )
        return int(result.get("updated_count", 0))

    def list_routing_policies(self) -> list[LLMRoutingPolicy]:
        return list_llm_routing_policies(self.db)

    def get_routing_policy(self, policy_id: uuid.UUID) -> LLMRoutingPolicy | None:
        return get_llm_routing_policy(self.db, policy_id)

    def create_routing_policy(self, payload) -> LLMRoutingPolicy:
        config_json = dict(payload.config_json or {})
        config_json["action_type"] = _parse_action(getattr(payload, "action_type", None))
        return create_llm_routing_policy(
            self.db,
            LLMRoutingPolicy(
                id=uuid.uuid4(),
                policy_code=payload.policy_code,
                name=payload.name,
                task_type=payload.task_type,
                mode=payload.mode,
                project_id=payload.project_id,
                provider_id=payload.provider_id,
                model_id=payload.model_id,
                enabled=payload.enabled,
                priority=payload.priority,
                config_json=config_json,
            ),
        )

    def update_routing_policy(self, policy_id: uuid.UUID, payload) -> LLMRoutingPolicy:
        item = get_llm_routing_policy(self.db, policy_id)
        if item is None:
            raise ValueError("llm routing policy not found")
        for field in ("name", "task_type", "mode", "project_id", "provider_id", "model_id", "enabled", "priority", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        action = getattr(payload, "action_type", None)
        if action is not None:
            cfg = dict(item.config_json or {})
            cfg["action_type"] = _parse_action(action)
            item.config_json = cfg
        return update_llm_routing_policy(self.db, item)

    def delete_routing_policy(self, policy_id: uuid.UUID) -> None:
        item = get_llm_routing_policy(self.db, policy_id)
        if item is None:
            raise ValueError("llm routing policy not found")
        delete_llm_routing_policy(self.db, item)

    def list_routing_candidates(self, *, policy_id: uuid.UUID | None = None) -> list[LLMRoutingCandidate]:
        return list_llm_routing_candidates(self.db, policy_id=policy_id)

    def get_routing_candidate(self, candidate_id: uuid.UUID) -> LLMRoutingCandidate | None:
        return get_llm_routing_candidate(self.db, candidate_id)

    def create_routing_candidate(self, payload) -> LLMRoutingCandidate:
        policy = get_llm_routing_policy(self.db, payload.policy_id)
        if policy is None:
            raise ValueError("llm routing policy not found")
        return create_llm_routing_candidate(
            self.db,
            LLMRoutingCandidate(
                id=uuid.uuid4(),
                policy_id=payload.policy_id,
                order_no=payload.order_no,
                provider_id=payload.provider_id,
                model_id=payload.model_id,
                enabled=payload.enabled,
                config_json=payload.config_json,
            ),
        )

    def update_routing_candidate(self, candidate_id: uuid.UUID, payload) -> LLMRoutingCandidate:
        item = get_llm_routing_candidate(self.db, candidate_id)
        if item is None:
            raise ValueError("llm routing candidate not found")
        for field in ("order_no", "provider_id", "model_id", "enabled", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        return update_llm_routing_candidate(self.db, item)

    def delete_routing_candidate(self, candidate_id: uuid.UUID) -> None:
        item = get_llm_routing_candidate(self.db, candidate_id)
        if item is None:
            raise ValueError("llm routing candidate not found")
        delete_llm_routing_candidate(self.db, item)

    def _build_candidate_from_provider_model(
        self,
        *,
        source: str,
        provider: LLMProvider | None,
        model: LLMModel | None,
        policy: LLMRoutingPolicy | None,
        candidate_row: LLMRoutingCandidate | None,
        task_type: str,
    ) -> ResolvedRouteCandidate | None:
        provider_timeout = ((provider.config_json or {}).get("timeout_seconds") if provider else None)
        provider_retries = ((provider.config_json or {}).get("max_retries") if provider else None)
        candidate_timeout = ((candidate_row.config_json or {}).get("timeout_seconds") if candidate_row else None)
        candidate_retries = ((candidate_row.config_json or {}).get("max_retries") if candidate_row else None)
        provider_name = (provider.provider_code if provider else settings.llm_provider_name)
        provider_kind = (provider.provider_kind if provider else settings.llm_provider_name)
        transport_kind = (provider.transport_kind if provider else provider_kind)
        eff_base, eff_key, eff_endpoint_type = _effective_model_endpoint(
            provider,
            model,
            settings_base_url=settings.llm_base_url,
            settings_api_key=settings.llm_api_key,
        )
        model_code = model.model_code if model else self._resolve_env_model_for_task(task_type)
        if not model_code:
            return None
        return ResolvedRouteCandidate(
            source=source,
            provider_name=provider_name,
            provider_kind=provider_kind,
            transport_kind=transport_kind,
            endpoint_type=eff_endpoint_type,
            base_url=eff_base,
            api_key=eff_key,
            model_code=model_code,
            timeout_seconds=int(candidate_timeout or provider_timeout or settings.llm_timeout_seconds),
            max_retries=int(candidate_retries or provider_retries or settings.llm_max_retries),
            policy_code=(policy.policy_code if policy else None),
            policy_id=(policy.id if policy else None),
            candidate_id=(candidate_row.id if candidate_row else None),
            order_no=(candidate_row.order_no if candidate_row else 1),
        )

    def _candidate_usable(self, c: ResolvedRouteCandidate) -> bool:
        if _api_key_required(c.transport_kind) and not (c.api_key or "").strip():
            return False
        return bool(c.model_code)

    def _policy_candidates(self, policy: LLMRoutingPolicy, task_type: str) -> list[ResolvedRouteCandidate]:
        candidates_rows = [row for row in list_llm_routing_candidates(self.db, policy_id=policy.id) if row.enabled]
        results: list[ResolvedRouteCandidate] = []
        if candidates_rows:
            for row in candidates_rows:
                provider = get_llm_provider(self.db, row.provider_id) if row.provider_id else None
                model = get_llm_model(self.db, row.model_id) if row.model_id else None
                if provider is None and model and model.provider_id:
                    provider = get_llm_provider(self.db, model.provider_id)
                if provider is None and policy.provider_id:
                    provider = get_llm_provider(self.db, policy.provider_id)
                if model is None and policy.model_id:
                    model = get_llm_model(self.db, policy.model_id)
                c = self._build_candidate_from_provider_model(
                    source="database_policy_candidate",
                    provider=provider,
                    model=model,
                    policy=policy,
                    candidate_row=row,
                    task_type=task_type,
                )
                if c is not None:
                    results.append(c)
            return sorted(results, key=lambda item: (item.order_no, item.policy_code or ""))

        provider = get_llm_provider(self.db, policy.provider_id) if policy.provider_id else None
        model = get_llm_model(self.db, policy.model_id) if policy.model_id else None
        if provider is None and model and model.provider_id:
            provider = get_llm_provider(self.db, model.provider_id)
        c = self._build_candidate_from_provider_model(
            source="database_policy",
            provider=provider,
            model=model,
            policy=policy,
            candidate_row=None,
            task_type=task_type,
        )
        return [c] if c is not None else []

    def _match_ranked_policies(
        self,
        *,
        task_type: str,
        mode: str,
        project_id: uuid.UUID | None,
        include_disabled: bool = False,
    ) -> list[LLMRoutingPolicy]:
        policies = self.list_routing_policies()
        filtered = [
            item
            for item in policies
            if (include_disabled or item.enabled)
            and item.task_type in {task_type, "default"}
            and item.mode in {mode, DEFAULT_MODE, "default"}
            and (item.project_id is None or item.project_id == project_id)
        ]
        return sorted(
            filtered,
            key=lambda item: (
                0 if item.project_id == project_id and item.project_id is not None else 1,
                0 if item.task_type == task_type else 1,
                0 if item.mode == mode else 1,
                item.priority,
                item.created_at,
            ),
        )

    def _env_fallback_candidate(self, *, task_type: str) -> ResolvedRouteCandidate:
        provider_name = settings.llm_task_provider_map_json.get(task_type) or settings.llm_task_provider_map_json.get("default") or settings.llm_provider_name
        provider_entry = settings.llm_providers_json.get(provider_name, {})
        provider_kind = str(provider_entry.get("provider_kind") or settings.llm_provider_name)
        transport_kind = str(provider_entry.get("transport_kind") or provider_kind)
        endpoint_type = str(provider_entry.get("endpoint_type") or "chat_completions")
        model_code = str(provider_entry.get("model") or self._resolve_env_model_for_task(task_type) or "") or None
        return ResolvedRouteCandidate(
            source="env_fallback",
            provider_name=provider_name,
            provider_kind=provider_kind,
            transport_kind=transport_kind,
            endpoint_type=endpoint_type,
            base_url=provider_entry.get("base_url") or settings.llm_base_url,
            api_key=provider_entry.get("api_key") or settings.llm_api_key,
            model_code=model_code,
            timeout_seconds=int(provider_entry.get("timeout_seconds") or settings.llm_timeout_seconds),
            max_retries=int(provider_entry.get("max_retries") or settings.llm_max_retries),
        )

    def resolve_route(self, *, task_type: str, mode: str | None = None, project_id: uuid.UUID | None = None) -> ResolvedRoute:
        normalized_mode = (mode or DEFAULT_MODE).strip() or DEFAULT_MODE
        ranked = self._match_ranked_policies(task_type=task_type, mode=normalized_mode, project_id=project_id)
        for policy in ranked:
            action_type = _policy_action_type(policy)
            if action_type == ACTION_INHERIT:
                continue
            if action_type == ACTION_DENY:
                return ResolvedRoute(
                    source="database_policy",
                    action_type=ACTION_DENY,
                    provider=None,
                    model=None,
                    policy=policy,
                    provider_name="",
                    provider_kind="",
                    transport_kind="",
                    endpoint_type="",
                    base_url=None,
                    api_key=None,
                    model_code=None,
                    timeout_seconds=int(settings.llm_timeout_seconds),
                    max_retries=int(settings.llm_max_retries),
                    candidates=[],
                )
            policy_candidates = [c for c in self._policy_candidates(policy, task_type) if self._candidate_usable(c)]
            if policy_candidates:
                first = policy_candidates[0]
                provider = get_llm_provider_by_code(self.db, first.provider_name)
                model = get_llm_model_by_code(self.db, first.model_code) if first.model_code else None
                return ResolvedRoute(
                    source=first.source,
                    action_type=ACTION_ROUTE,
                    provider=provider,
                    model=model,
                    policy=policy,
                    provider_name=first.provider_name,
                    provider_kind=first.provider_kind,
                    transport_kind=first.transport_kind,
                    endpoint_type=first.endpoint_type,
                    base_url=first.base_url,
                    api_key=first.api_key,
                    model_code=first.model_code,
                    timeout_seconds=first.timeout_seconds,
                    max_retries=first.max_retries,
                    candidates=policy_candidates,
                )

        if ranked:
            return ResolvedRoute(
                source="database_exhausted",
                action_type=ACTION_DENY,
                provider=None,
                model=None,
                policy=None,
                provider_name="",
                provider_kind="",
                transport_kind="",
                endpoint_type="",
                base_url=None,
                api_key=None,
                model_code=None,
                timeout_seconds=int(settings.llm_timeout_seconds),
                max_retries=int(settings.llm_max_retries),
                candidates=[],
            )

        env_candidate = self._env_fallback_candidate(task_type=task_type)
        return ResolvedRoute(
            source="env_fallback",
            action_type=ACTION_ROUTE,
            provider=None,
            model=None,
            policy=None,
            provider_name=env_candidate.provider_name,
            provider_kind=env_candidate.provider_kind,
            transport_kind=env_candidate.transport_kind,
            endpoint_type=env_candidate.endpoint_type,
            base_url=env_candidate.base_url,
            api_key=env_candidate.api_key,
            model_code=env_candidate.model_code,
            timeout_seconds=env_candidate.timeout_seconds,
            max_retries=env_candidate.max_retries,
            candidates=[env_candidate] if self._candidate_usable(env_candidate) else [],
        )

    def resolve_route_preview(
        self,
        *,
        task_type: str,
        mode: str | None = None,
        project_id: uuid.UUID | None = None,
        include_disabled_policies: bool = False,
    ) -> dict:
        normalized_mode = (mode or DEFAULT_MODE).strip() or DEFAULT_MODE
        ranked = self._match_ranked_policies(
            task_type=task_type,
            mode=normalized_mode,
            project_id=project_id,
            include_disabled=include_disabled_policies,
        )
        matched_policies = [
            {
                "id": str(p.id),
                "policy_code": p.policy_code,
                "task_type": p.task_type,
                "mode": p.mode,
                "project_id": str(p.project_id) if p.project_id else None,
                "priority": p.priority,
                "enabled": p.enabled,
                "action_type": _policy_action_type(p),
            }
            for p in ranked
        ]
        selected = self.resolve_route(task_type=task_type, mode=normalized_mode, project_id=project_id)
        return {
            "task_type": task_type,
            "mode": normalized_mode,
            "project_id": project_id,
            "matched_policies": matched_policies,
            "selected_policy": {
                "id": str(selected.policy.id),
                "policy_code": selected.policy.policy_code,
                "task_type": selected.policy.task_type,
                "mode": selected.policy.mode,
                "project_id": str(selected.policy.project_id) if selected.policy.project_id else None,
                "priority": selected.policy.priority,
                "action_type": _policy_action_type(selected.policy),
            }
            if selected.policy
            else None,
            "action_type": selected.action_type,
            "candidates": [
                {
                    "source": c.source,
                    "provider_code": c.provider_name,
                    "provider_kind": c.provider_kind,
                    "transport_kind": c.transport_kind,
                    "endpoint_type": c.endpoint_type,
                    "model_code": c.model_code,
                    "timeout_seconds": c.timeout_seconds,
                    "max_retries": c.max_retries,
                    "policy_code": c.policy_code,
                    "candidate_id": str(c.candidate_id) if c.candidate_id else None,
                    "order_no": c.order_no,
                    "has_api_key": bool(c.api_key),
                    "usable": self._candidate_usable(c),
                }
                for c in selected.candidates
            ],
            "fallback": {
                "provider_code": self._env_fallback_candidate(task_type=task_type).provider_name,
                "model_code": self._env_fallback_candidate(task_type=task_type).model_code,
            },
        }

    def _resolve_env_model_for_task(self, task_type: str) -> str | None:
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
        return mapping.get(task_type) or settings.llm_model


def _policy_action_type(policy: LLMRoutingPolicy | None) -> str:
    if policy is None:
        return ACTION_ROUTE
    return _parse_action((policy.config_json or {}).get("action_type"))


def mask_secret(secret: str | None) -> str | None:
    if not secret:
        return None
    if len(secret) <= 8:
        return "*" * len(secret)
    return f"{secret[:4]}***{secret[-4:]}"
