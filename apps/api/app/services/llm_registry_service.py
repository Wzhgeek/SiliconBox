from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from urllib.error import HTTPError
from urllib.error import URLError
from urllib.parse import urljoin
from urllib.request import Request
from urllib.request import urlopen

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.llm import LLMModel
from app.models.llm import LLMProvider
from app.models.llm import LLMRoutingPolicy
from app.repositories.llm import create_llm_model
from app.repositories.llm import create_llm_provider
from app.repositories.llm import create_llm_routing_policy
from app.repositories.llm import get_llm_model
from app.repositories.llm import get_llm_model_by_code
from app.repositories.llm import get_llm_provider
from app.repositories.llm import get_llm_provider_by_code
from app.repositories.llm import get_llm_routing_policy
from app.repositories.llm import get_llm_routing_policy_by_code
from app.repositories.llm import list_llm_models
from app.repositories.llm import list_llm_providers
from app.repositories.llm import list_llm_routing_policies
from app.repositories.llm import update_llm_model
from app.repositories.llm import update_llm_provider
from app.repositories.llm import update_llm_routing_policy


DEFAULT_MODE = "balanced"


def _strip_opt(val: object) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _merge_existing_provider_bootstrap_credentials(provider: LLMProvider, payload: dict) -> None:
    """Avoid wiping DB-persisted API keys when .env / LLM_PROVIDERS_JSON omits secrets on startup."""
    ui_managed = (provider.config_json or {}).get("key_managed_by") == "ui"
    incoming_key = _strip_opt(payload.get("api_key"))
    incoming_url = _strip_opt(payload.get("base_url"))
    sk = _strip_opt(settings.llm_api_key)
    su = _strip_opt(settings.llm_base_url)

    if ui_managed:
        # 控制面写入的密钥：不被空环境变量覆盖；Base URL 仍可从非空 env 同步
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
class ResolvedRoute:
    source: str
    provider: LLMProvider | None
    model: LLMModel | None
    policy: LLMRoutingPolicy | None
    provider_name: str
    provider_kind: str
    base_url: str | None
    api_key: str | None
    model_code: str | None
    timeout_seconds: int
    max_retries: int


class LLMRegistryService:
    def __init__(self, db: Session):
        self.db = db

    def bootstrap_from_settings(self) -> None:
        provider_entries = settings.llm_providers_json or {}
        if not provider_entries:
            provider_entries = {
                settings.llm_provider_name: {
                    "provider_kind": settings.llm_provider_name,
                    "base_url": settings.llm_base_url,
                    "api_key": settings.llm_api_key,
                    "model": settings.llm_model,
                }
            }

        # Normalize "provider" entries coming from env.
        # Historically we used provider codes like primary/fast/long_context/reasoning to represent use-cases
        # for the same Volc Ark endpoint. UI expects real providers (e.g. volcengine, deepseek).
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
                "base_url": base_url,
                "api_key": api_key,
                "enabled": True,
                "bootstrap_aliases": sorted(list(alias_payloads.keys())),
            }
            for a in volc_aliases:
                if a in provider_entries:
                    alias_to_real_provider[a] = "volcengine"

        created_provider_ids: dict[str, uuid.UUID] = {}
        for provider_code, payload in normalized_entries.items():
            provider = get_llm_provider_by_code(self.db, provider_code)
            display_name = str(payload.get("display_name") or provider_code.replace("_", " ").title())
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
                        provider_kind=str(payload.get("provider_kind") or settings.llm_provider_name),
                        base_url=p_url if p_url is not None else su,
                        api_key=p_key if p_key is not None else sk,
                        enabled=bool(payload.get("enabled", True)),
                        config_json={
                            "bootstrap_source": "env",
                            **{k: v for k, v in payload.items() if k not in {"provider_kind", "base_url", "api_key", "model", "enabled", "display_name"}},
                        },
                    ),
                )
            else:
                # Upgrade env-bootstrapped provider display_name to the latest friendly name.
                # (e.g. volcengine: 火山方舟 -> 豆包)
                if (not provider.display_name) or (
                    (provider.config_json or {}).get("bootstrap_source") == "env" and provider.display_name in {"火山方舟", provider_code}
                ):
                    provider.display_name = display_name
                provider.provider_kind = str(payload.get("provider_kind") or provider.provider_kind or settings.llm_provider_name)
                _merge_existing_provider_bootstrap_credentials(provider, payload)
                provider.enabled = bool(payload.get("enabled", provider.enabled))
                provider.config_json = {
                    **(provider.config_json or {}),
                    "bootstrap_source": "env",
                }
                provider = update_llm_provider(self.db, provider)
            created_provider_ids[provider_code] = provider.id

        # If the user created DeepSeek via UI (not env), include it as a default candidate.
        deepseek_provider = get_llm_provider_by_code(self.db, "deepseek")
        if deepseek_provider is None:
            # Create a placeholder provider so UI always shows DeepSeek (user can fill api_key later).
            deepseek_provider = create_llm_provider(
                self.db,
                LLMProvider(
                    id=uuid.uuid4(),
                    provider_code="deepseek",
                    display_name="DeepSeek",
                    provider_kind="openai_compatible",
                    base_url="https://api.deepseek.com",
                    api_key="",
                    enabled=False,
                    config_json={"bootstrap_source": "env", "placeholder": True},
                ),
            )
        if deepseek_provider is not None and deepseek_provider.enabled:
            created_provider_ids["deepseek"] = deepseek_provider.id

        # Disable alias providers to avoid confusing the UI.
        for alias_code, real_code in alias_to_real_provider.items():
            alias_item = get_llm_provider_by_code(self.db, alias_code)
            if alias_item is not None and alias_item.enabled:
                alias_item.enabled = False
                alias_item.config_json = {**(alias_item.config_json or {}), "bootstrap_source": "env", "deprecated": True, "real_provider": real_code}
                update_llm_provider(self.db, alias_item)
            # Keep compatibility: if policies still reference alias codes, resolve them to real provider id.
            if real_code in created_provider_ids:
                created_provider_ids[alias_code] = created_provider_ids[real_code]

        # Build model bootstrap entries from task->provider mapping so display_name is human-friendly.
        def _task_label(task: str) -> str:
            mapping = {
                "default": "Default",
                "extract": "Extract",
                "simulation_plan": "Simulation Plan",
                "simulation_decision": "Simulation Decision",
                "simulation_reflection": "Simulation Reflection",
                "graph_judge": "Graph Judge",
                "report_builder": "Report Builder",
                "report_builder_executive": "Report Executive",
                "report_builder_rounds": "Report Round Overview",
                "report_builder_turning_points": "Report Turning Points",
                "report_builder_agents": "Report Agent Analysis",
                "report_builder_graph": "Report Graph Analysis",
                "report_builder_interactions": "Report Interaction Analysis",
                "report_builder_branches": "Report Branch Analysis",
                "report_builder_risks": "Report Risks",
                "report_chat": "Report Chat",
                "dialogue": "Dialogue",
            }
            return mapping.get(task, task)

        task_provider_map = settings.llm_task_provider_map_json or {"default": settings.llm_provider_name}
        model_bootstrap_entries: dict[str, dict] = {}

        deepseek_available = "deepseek" in created_provider_ids
        if deepseek_available:
            # Create standard DeepSeek models so routing policies can point to real model_code values.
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
                    "display_name": f"{provider_display} · {_task_label(task_type)}",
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
                        enabled=True,
                        capabilities_json=payload.get("capabilities_json") or {},
                        config_json={"bootstrap_source": "env"},
                    ),
                )
            else:
                if provider_id:
                    model.provider_id = provider_id
                # Upgrade env-bootstrapped models to human-friendly display names.
                if (not model.display_name) or (model.display_name == model.model_code) or (
                    (model.config_json or {}).get("bootstrap_source") == "env" and str(model.display_name).startswith("火山方舟 · ")
                ):
                    model.display_name = payload["display_name"]
                model.model_family = payload.get("model_family") or model.model_family
                model.context_window = model.context_window or payload.get("context_window")
                model.config_json = {**(model.config_json or {}), "bootstrap_source": "env"}
                model = update_llm_model(self.db, model)
            created_model_ids[model_code] = model.id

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
                        config_json={"bootstrap_source": "env"},
                    ),
                )
            else:
                item.provider_id = provider_id or item.provider_id
                item.model_id = model_id or item.model_id
                item.enabled = True
                item.config_json = {**(item.config_json or {}), "bootstrap_source": "env"}
                update_llm_routing_policy(self.db, item)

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
                base_url=payload.base_url,
                api_key=payload.api_key,
                enabled=payload.enabled,
                config_json=cfg,
            ),
        )

    def update_provider(self, provider_id: uuid.UUID, payload) -> LLMProvider:
        item = get_llm_provider(self.db, provider_id)
        if item is None:
            raise ValueError("llm provider not found")
        was_enabled = bool(item.enabled)
        for field in ("display_name", "provider_kind", "base_url", "api_key", "enabled", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        item.config_json = {**(item.config_json or {}), "key_managed_by": "ui"}
        item = update_llm_provider(self.db, item)

        # If DeepSeek was just enabled, ensure its default models exist.
        try:
            if item.provider_code == "deepseek" and item.enabled and not was_enabled:
                self._ensure_deepseek_models(provider_id=item.id)
        except Exception:
            pass

        # Best-effort: when enabling an OpenAI-compatible provider, fetch upstream model names
        # and store them into model.config_json["upstream_display_name"] for UI display.
        try:
            if item.enabled and item.provider_kind == "openai_compatible" and item.base_url and item.api_key:
                self.sync_upstream_model_names(provider_id=item.id)
        except Exception:
            # Do not block provider updates if upstream fetch fails.
            pass
        return item

    def delete_provider(self, provider_id: uuid.UUID) -> None:
        item = get_llm_provider(self.db, provider_id)
        if item is None:
            raise ValueError("llm provider not found")
        from app.repositories.llm import delete_llm_provider

        delete_llm_provider(self.db, item)

    def list_models(self) -> list[LLMModel]:
        return list_llm_models(self.db)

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
                        enabled=True,
                        capabilities_json={},
                        config_json={"bootstrap_source": "system"},
                    ),
                )
                updated += 1
            else:
                if item.provider_id != provider_id:
                    item.provider_id = provider_id
                if not item.display_name or item.display_name == item.model_code:
                    item.display_name = display_name
                if not item.model_family:
                    item.model_family = family
                item.enabled = True
                item.config_json = {**(item.config_json or {}), "bootstrap_source": (item.config_json or {}).get("bootstrap_source") or "system"}
                update_llm_model(self.db, item)
        return updated

    def _ensure_deepseek_default_policies(self, *, provider_id: uuid.UUID) -> int:
        deepseek_chat = get_llm_model_by_code(self.db, "deepseek-chat")
        deepseek_reasoner = get_llm_model_by_code(self.db, "deepseek-reasoner")
        if deepseek_chat is None:
            return 0

        def _model_for_task(task_type: str) -> uuid.UUID | None:
            if task_type in {"report_chat", "graph_judge"} and deepseek_reasoner is not None:
                return deepseek_reasoner.id
            return deepseek_chat.id

        # Use known task set from settings plus common defaults.
        task_types = set((settings.llm_task_provider_map_json or {}).keys()) | {
            "default",
            "extract",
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
        }

        updated = 0
        for task_type in sorted(t for t in task_types if t):
            policy_code = f"env-{DEFAULT_MODE}-{task_type}"
            item = get_llm_routing_policy_by_code(self.db, policy_code)
            model_id = _model_for_task(task_type)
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
                        priority=1,
                        config_json={"bootstrap_source": "system", "default_provider": "deepseek"},
                    ),
                )
                updated += 1
            else:
                changed = False
                if item.provider_id != provider_id:
                    item.provider_id = provider_id
                    changed = True
                if model_id and item.model_id != model_id:
                    item.model_id = model_id
                    changed = True
                if not item.enabled:
                    item.enabled = True
                    changed = True
                if item.priority != 1:
                    item.priority = 1
                    changed = True
                cfg = dict(item.config_json or {})
                if cfg.get("default_provider") != "deepseek":
                    cfg["default_provider"] = "deepseek"
                    cfg["bootstrap_source"] = cfg.get("bootstrap_source") or "system"
                    item.config_json = cfg
                    changed = True
                if changed:
                    update_llm_routing_policy(self.db, item)
                    updated += 1
        return updated

    def sync_upstream_model_names(self, *, provider_id: uuid.UUID) -> int:
        provider = get_llm_provider(self.db, provider_id)
        if provider is None:
            raise ValueError("llm provider not found")
        if provider.provider_code == "deepseek":
            # DeepSeek doesn't reliably provide a friendly /models name; ensure baseline models exist.
            self._ensure_deepseek_models(provider_id=provider_id)
            return self._ensure_deepseek_default_policies(provider_id=provider_id)
        if not provider.base_url or not provider.api_key:
            return 0

        # OpenAI-compatible: GET {base_url}/models
        models_url = urljoin(provider.base_url.rstrip("/") + "/", "models")
        req = Request(
            models_url,
            method="GET",
            headers={
                "Authorization": f"Bearer {provider.api_key}",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError):
            return 0

        try:
            payload = json.loads(raw)
        except Exception:
            return 0

        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, list):
            return 0

        upstream_by_id: dict[str, str] = {}
        for m in data:
            if not isinstance(m, dict):
                continue
            mid = m.get("id") or m.get("model") or m.get("name")
            if not mid:
                continue
            mid = str(mid)
            # Some providers include name/display_name; OpenAI usually doesn't.
            name = m.get("display_name") or m.get("name") or m.get("title")
            if name:
                upstream_by_id[mid] = str(name)

        if not upstream_by_id:
            return 0

        updated = 0
        for item in self.list_models():
            if item.provider_id != provider_id:
                continue
            upstream_name = upstream_by_id.get(item.model_code)
            if not upstream_name:
                continue
            cfg = dict(item.config_json or {})
            if cfg.get("upstream_display_name") != upstream_name:
                cfg["upstream_display_name"] = upstream_name
                item.config_json = cfg
                # If display_name is still bootstrap-generated, replace with upstream name.
                if (item.display_name == item.model_code) or (" · " in item.display_name):
                    item.display_name = upstream_name
                update_llm_model(self.db, item)
                updated += 1
        return updated

    def get_model(self, model_id: uuid.UUID) -> LLMModel | None:
        return get_llm_model(self.db, model_id)

    def create_model(self, payload) -> LLMModel:
        return create_llm_model(
            self.db,
            LLMModel(
                id=uuid.uuid4(),
                provider_id=payload.provider_id,
                model_code=payload.model_code,
                display_name=payload.display_name,
                model_family=payload.model_family,
                context_window=payload.context_window,
                enabled=payload.enabled,
                capabilities_json=payload.capabilities_json,
                config_json=payload.config_json,
            ),
        )

    def update_model(self, model_id: uuid.UUID, payload) -> LLMModel:
        item = get_llm_model(self.db, model_id)
        if item is None:
            raise ValueError("llm model not found")
        for field in ("provider_id", "display_name", "model_family", "context_window", "enabled", "capabilities_json", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        return update_llm_model(self.db, item)

    def delete_model(self, model_id: uuid.UUID) -> None:
        item = get_llm_model(self.db, model_id)
        if item is None:
            raise ValueError("llm model not found")
        from app.repositories.llm import delete_llm_model

        delete_llm_model(self.db, item)

    def list_routing_policies(self) -> list[LLMRoutingPolicy]:
        return list_llm_routing_policies(self.db)

    def get_routing_policy(self, policy_id: uuid.UUID) -> LLMRoutingPolicy | None:
        return get_llm_routing_policy(self.db, policy_id)

    def create_routing_policy(self, payload) -> LLMRoutingPolicy:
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
                config_json=payload.config_json,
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
        return update_llm_routing_policy(self.db, item)

    def delete_routing_policy(self, policy_id: uuid.UUID) -> None:
        item = get_llm_routing_policy(self.db, policy_id)
        if item is None:
            raise ValueError("llm routing policy not found")
        from app.repositories.llm import delete_llm_routing_policy

        delete_llm_routing_policy(self.db, item)

    def resolve_route(self, *, task_type: str, mode: str | None = None, project_id: uuid.UUID | None = None) -> ResolvedRoute:
        normalized_mode = (mode or DEFAULT_MODE).strip() or DEFAULT_MODE
        policies = self.list_routing_policies()
        ranked = sorted(
            [
                item
                for item in policies
                if item.enabled
                and item.task_type in {task_type, "default"}
                and item.mode in {normalized_mode, DEFAULT_MODE, "default"}
                and (item.project_id is None or item.project_id == project_id)
            ],
            key=lambda item: (
                0 if item.project_id == project_id and item.project_id is not None else 1,
                0 if item.task_type == task_type else 1,
                0 if item.mode == normalized_mode else 1,
                item.priority,
                item.created_at,
            ),
        )
        if ranked:
            # Pick the first usable policy: provider must exist+enabled, and api_key should be present
            # for OpenAI-compatible providers; otherwise continue to next policy (fallback).
            policy = None
            provider = None
            model = None
            for candidate in ranked:
                p = get_llm_provider(self.db, candidate.provider_id) if candidate.provider_id else None
                m = get_llm_model(self.db, candidate.model_id) if candidate.model_id else None
                if p is None or not getattr(p, "enabled", True):
                    continue
                if (p.provider_kind or "") == "openai_compatible" and not (p.api_key or "").strip():
                    # configured but missing credential: skip to another provider (e.g. volcengine)
                    continue
                policy = candidate
                provider = p
                model = m
                break

            if policy is None:
                ranked = []
            else:
                provider_timeout = ((provider.config_json or {}).get("timeout_seconds") if provider else None)
                provider_retries = ((provider.config_json or {}).get("max_retries") if provider else None)
                return ResolvedRoute(
                    source="database_policy",
                    provider=provider,
                    model=model,
                    policy=policy,
                    provider_name=(provider.provider_code if provider else settings.llm_provider_name),
                    provider_kind=(provider.provider_kind if provider else settings.llm_provider_name),
                    base_url=(provider.base_url if provider else settings.llm_base_url),
                    api_key=(provider.api_key if provider else settings.llm_api_key),
                    model_code=(model.model_code if model else self._resolve_env_model_for_task(task_type)),
                    timeout_seconds=int(provider_timeout or settings.llm_timeout_seconds),
                    max_retries=int(provider_retries or settings.llm_max_retries),
                )
        provider_name = settings.llm_task_provider_map_json.get(task_type) or settings.llm_task_provider_map_json.get("default") or settings.llm_provider_name
        provider_entry = settings.llm_providers_json.get(provider_name, {})
        return ResolvedRoute(
            source="env_fallback",
            provider=None,
            model=None,
            policy=None,
            provider_name=provider_name,
            provider_kind=str(provider_entry.get("provider_kind") or settings.llm_provider_name),
            base_url=provider_entry.get("base_url") or settings.llm_base_url,
            api_key=provider_entry.get("api_key") or settings.llm_api_key,
            model_code=str(provider_entry.get("model") or self._resolve_env_model_for_task(task_type) or "") or None,
            timeout_seconds=int(provider_entry.get("timeout_seconds") or settings.llm_timeout_seconds),
            max_retries=int(provider_entry.get("max_retries") or settings.llm_max_retries),
        )

    def _build_env_model_entries(self) -> dict[str, dict]:
        entries: dict[str, dict] = {}
        provider_name = settings.llm_provider_name
        for task, model_code in {
            "default": settings.llm_model,
            "fast": settings.llm_fast_model,
            "reasoning": settings.llm_reasoning_model,
            "extract": settings.llm_extract_model,
            "simulation": settings.llm_simulation_model,
            "reflection": settings.llm_reflection_model,
            "graph_judge": settings.llm_graph_judge_model,
            "report": settings.llm_report_model,
            "chat": settings.llm_chat_model,
            "dialogue": settings.llm_dialogue_model,
        }.items():
            if not model_code:
                continue
            entries[model_code] = {
                "provider_code": provider_name,
                "display_name": model_code,
                "model_family": task,
            }
        for provider_code, payload in (settings.llm_providers_json or {}).items():
            model_code = payload.get("model")
            if not model_code:
                continue
            entries.setdefault(
                model_code,
                {
                    "provider_code": provider_code,
                    "display_name": str(model_code),
                    "model_family": "default",
                },
            )
        return entries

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


def mask_secret(secret: str | None) -> str | None:
    if not secret:
        return None
    if len(secret) <= 8:
        return "*" * len(secret)
    return f"{secret[:4]}***{secret[-4:]}"
