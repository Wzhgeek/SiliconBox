from __future__ import annotations

import uuid
from dataclasses import dataclass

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

        created_provider_ids: dict[str, uuid.UUID] = {}
        for provider_code, payload in provider_entries.items():
            provider = get_llm_provider_by_code(self.db, provider_code)
            display_name = str(payload.get("display_name") or provider_code.replace("_", " ").title())
            if provider is None:
                provider = create_llm_provider(
                    self.db,
                    LLMProvider(
                        id=uuid.uuid4(),
                        provider_code=provider_code,
                        display_name=display_name,
                        provider_kind=str(payload.get("provider_kind") or settings.llm_provider_name),
                        base_url=payload.get("base_url") or settings.llm_base_url,
                        api_key=payload.get("api_key") or settings.llm_api_key,
                        enabled=bool(payload.get("enabled", True)),
                        config_json={
                            "bootstrap_source": "env",
                            **{k: v for k, v in payload.items() if k not in {"provider_kind", "base_url", "api_key", "model", "enabled", "display_name"}},
                        },
                    ),
                )
            else:
                provider.display_name = provider.display_name or display_name
                provider.provider_kind = str(payload.get("provider_kind") or provider.provider_kind or settings.llm_provider_name)
                provider.base_url = payload.get("base_url") or provider.base_url or settings.llm_base_url
                provider.api_key = payload.get("api_key") or provider.api_key or settings.llm_api_key
                provider.enabled = bool(payload.get("enabled", provider.enabled))
                provider.config_json = {
                    **(provider.config_json or {}),
                    "bootstrap_source": "env",
                }
                provider = update_llm_provider(self.db, provider)
            created_provider_ids[provider_code] = provider.id

        model_bootstrap_entries = self._build_env_model_entries()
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
                model.provider_id = model.provider_id or provider_id
                model.display_name = model.display_name or payload["display_name"]
                model.model_family = model.model_family or payload.get("model_family")
                model.context_window = model.context_window or payload.get("context_window")
                model.config_json = {**(model.config_json or {}), "bootstrap_source": "env"}
                model = update_llm_model(self.db, model)
            created_model_ids[model_code] = model.id

        task_provider_map = settings.llm_task_provider_map_json or {"default": settings.llm_provider_name}
        for task_type, provider_code in task_provider_map.items():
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
                config_json=payload.config_json,
            ),
        )

    def update_provider(self, provider_id: uuid.UUID, payload) -> LLMProvider:
        item = get_llm_provider(self.db, provider_id)
        if item is None:
            raise ValueError("llm provider not found")
        for field in ("display_name", "provider_kind", "base_url", "api_key", "enabled", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        return update_llm_provider(self.db, item)

    def delete_provider(self, provider_id: uuid.UUID) -> None:
        item = get_llm_provider(self.db, provider_id)
        if item is None:
            raise ValueError("llm provider not found")
        from app.repositories.llm import delete_llm_provider

        delete_llm_provider(self.db, item)

    def list_models(self) -> list[LLMModel]:
        return list_llm_models(self.db)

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
            policy = ranked[0]
            provider = get_llm_provider(self.db, policy.provider_id) if policy.provider_id else None
            model = get_llm_model(self.db, policy.model_id) if policy.model_id else None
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
            "simulation_plan": settings.llm_simulation_model or settings.llm_fast_model or settings.llm_model,
            "simulation_reflection": settings.llm_reflection_model or settings.llm_fast_model or settings.llm_model,
            "simulation_decision": settings.llm_simulation_model or settings.llm_fast_model or settings.llm_model,
            "graph_judge": settings.llm_graph_judge_model or settings.llm_fast_model or settings.llm_model,
            "report_builder": settings.llm_report_model or settings.llm_reasoning_model or settings.llm_model,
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
