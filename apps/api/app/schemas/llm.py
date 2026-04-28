from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field


class LLMBaseModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=())


class LLMProviderCreateRequest(LLMBaseModel):
    provider_code: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    provider_kind: str = Field(min_length=1, max_length=64)
    transport_kind: str = Field(default="openai_compatible", min_length=1, max_length=64)
    endpoint_type: str = Field(default="chat_completions", min_length=1, max_length=64)
    base_url: str | None = None
    api_key: str | None = None
    enabled: bool = True
    config_json: dict = Field(default_factory=dict)


class LLMProviderUpdateRequest(LLMBaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    provider_kind: str | None = Field(default=None, min_length=1, max_length=64)
    transport_kind: str | None = Field(default=None, min_length=1, max_length=64)
    endpoint_type: str | None = Field(default=None, min_length=1, max_length=64)
    base_url: str | None = None
    api_key: str | None = None
    enabled: bool | None = None
    health_status: str | None = Field(default=None, min_length=1, max_length=32)
    config_json: dict | None = None


class LLMProviderItem(LLMBaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    provider_code: str
    display_name: str
    provider_kind: str
    transport_kind: str = "openai_compatible"
    endpoint_type: str = "chat_completions"
    base_url: str | None = None
    api_key_masked: str | None = None
    enabled: bool
    health_status: str = "unknown"
    config_json: dict
    created_at: datetime
    updated_at: datetime


class LLMModelCreateRequest(LLMBaseModel):
    provider_id: UUID | None = None
    model_code: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=255)
    # 与供应商默认不同的接入点（可选，聚合网关/豆包多 endpoint 时按模型配置）
    base_url: str | None = None
    api_key: str | None = None
    model_family: str | None = Field(default=None, max_length=64)
    context_window: int | None = Field(default=None, ge=1)
    upstream_model_id: str | None = Field(default=None, max_length=128)
    enabled: bool = True
    capabilities_json: dict = Field(default_factory=dict)
    tags_json: list = Field(default_factory=list)
    config_json: dict = Field(default_factory=dict)


class LLMModelUpdateRequest(LLMBaseModel):
    provider_id: UUID | None = None
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    base_url: str | None = None
    api_key: str | None = None
    model_family: str | None = Field(default=None, max_length=64)
    context_window: int | None = Field(default=None, ge=1)
    upstream_model_id: str | None = Field(default=None, max_length=128)
    enabled: bool | None = None
    capabilities_json: dict | None = None
    tags_json: list | None = None
    config_json: dict | None = None


class LLMModelItem(LLMBaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    provider_id: UUID | None = None
    base_url: str | None = None
    api_key_masked: str | None = None
    model_code: str
    display_name: str
    upstream_display_name: str | None = None
    model_family: str | None = None
    context_window: int | None = None
    upstream_model_id: str | None = None
    enabled: bool
    capabilities_json: dict
    tags_json: list
    config_json: dict
    created_at: datetime
    updated_at: datetime


class LLMModelCatalogItem(LLMBaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    provider_id: UUID
    model_code: str
    display_name: str
    model_family: str | None = None
    context_window: int | None = None
    enabled: bool
    capabilities_json: dict
    pricing_json: dict
    source_meta_json: dict
    created_at: datetime
    updated_at: datetime


class LLMProviderModelDiscoverRequest(LLMBaseModel):
    import_all: bool = True
    overwrite_existing: bool = False
    mark_new_enabled: bool = True
    max_items: int = Field(default=200, ge=1, le=1000)


class LLMProviderModelDiscoverResponse(LLMBaseModel):
    provider_id: UUID
    provider_code: str
    discovered_total: int
    imported_count: int
    updated_count: int
    models: list[dict] = Field(default_factory=list)


class LLMRoutingPolicyCreateRequest(LLMBaseModel):
    policy_code: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=255)
    task_type: str = Field(min_length=1, max_length=64)
    mode: str = Field(default="default", min_length=1, max_length=64)
    project_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    enabled: bool = True
    priority: int = 100
    action_type: str = Field(default="route", min_length=1, max_length=32)
    config_json: dict = Field(default_factory=dict)


class LLMRoutingPolicyUpdateRequest(LLMBaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    task_type: str | None = Field(default=None, min_length=1, max_length=64)
    mode: str | None = Field(default=None, min_length=1, max_length=64)
    project_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    enabled: bool | None = None
    priority: int | None = None
    action_type: str | None = Field(default=None, min_length=1, max_length=32)
    config_json: dict | None = None


class LLMRoutingPolicyItem(LLMBaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    policy_code: str
    name: str
    task_type: str
    mode: str
    project_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    enabled: bool
    priority: int
    action_type: str = "route"
    config_json: dict
    created_at: datetime
    updated_at: datetime


class LLMRoutingCandidateCreateRequest(LLMBaseModel):
    policy_id: UUID
    order_no: int = Field(ge=1, le=1000)
    provider_id: UUID | None = None
    model_id: UUID | None = None
    enabled: bool = True
    config_json: dict = Field(default_factory=dict)


class LLMRoutingCandidateUpdateRequest(LLMBaseModel):
    order_no: int | None = Field(default=None, ge=1, le=1000)
    provider_id: UUID | None = None
    model_id: UUID | None = None
    enabled: bool | None = None
    config_json: dict | None = None


class LLMRoutingCandidateItem(LLMBaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    policy_id: UUID
    order_no: int
    provider_id: UUID | None = None
    model_id: UUID | None = None
    enabled: bool
    config_json: dict
    created_at: datetime
    updated_at: datetime


class LLMResolvePreviewRequest(LLMBaseModel):
    task_type: str = Field(min_length=1, max_length=64)
    mode: str = Field(default="balanced", min_length=1, max_length=64)
    project_id: UUID | None = None
    include_disabled_policies: bool = False


class LLMResolveResponse(LLMBaseModel):
    task_type: str
    mode: str
    project_id: UUID | None = None
    source: str
    action_type: str = "route"
    provider: dict
    model: dict
    policy: dict | None = None
    candidates: list[dict] = Field(default_factory=list)
    resolution_meta: dict = Field(default_factory=dict)


class LLMResolvePreviewResponse(LLMBaseModel):
    task_type: str
    mode: str
    project_id: UUID | None = None
    matched_policies: list[dict] = Field(default_factory=list)
    selected_policy: dict | None = None
    action_type: str = "route"
    candidates: list[dict] = Field(default_factory=list)
    fallback: dict = Field(default_factory=dict)


class LLMModelConnectivityResponse(LLMBaseModel):
    ok: bool
    message: str
    latency_ms: int | None = None
    model_code: str
    provider_code: str | None = None
    provider_kind: str | None = None
