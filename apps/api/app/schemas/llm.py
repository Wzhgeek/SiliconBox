from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field


class LLMProviderCreateRequest(BaseModel):
    provider_code: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    provider_kind: str = Field(min_length=1, max_length=64)
    base_url: str | None = None
    api_key: str | None = None
    enabled: bool = True
    config_json: dict = Field(default_factory=dict)


class LLMProviderUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    provider_kind: str | None = Field(default=None, min_length=1, max_length=64)
    base_url: str | None = None
    api_key: str | None = None
    enabled: bool | None = None
    config_json: dict | None = None


class LLMProviderItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider_code: str
    display_name: str
    provider_kind: str
    base_url: str | None = None
    api_key_masked: str | None = None
    enabled: bool
    config_json: dict
    created_at: datetime
    updated_at: datetime


class LLMModelCreateRequest(BaseModel):
    provider_id: UUID | None = None
    model_code: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=255)
    model_family: str | None = Field(default=None, max_length=64)
    context_window: int | None = Field(default=None, ge=1)
    enabled: bool = True
    capabilities_json: dict = Field(default_factory=dict)
    config_json: dict = Field(default_factory=dict)


class LLMModelUpdateRequest(BaseModel):
    provider_id: UUID | None = None
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    model_family: str | None = Field(default=None, max_length=64)
    context_window: int | None = Field(default=None, ge=1)
    enabled: bool | None = None
    capabilities_json: dict | None = None
    config_json: dict | None = None


class LLMModelItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider_id: UUID | None = None
    model_code: str
    display_name: str
    upstream_display_name: str | None = None
    model_family: str | None = None
    context_window: int | None = None
    enabled: bool
    capabilities_json: dict
    config_json: dict
    created_at: datetime
    updated_at: datetime


class LLMRoutingPolicyCreateRequest(BaseModel):
    policy_code: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=255)
    task_type: str = Field(min_length=1, max_length=64)
    mode: str = Field(default="default", min_length=1, max_length=64)
    project_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    enabled: bool = True
    priority: int = 100
    config_json: dict = Field(default_factory=dict)


class LLMRoutingPolicyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    task_type: str | None = Field(default=None, min_length=1, max_length=64)
    mode: str | None = Field(default=None, min_length=1, max_length=64)
    project_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    enabled: bool | None = None
    priority: int | None = None
    config_json: dict | None = None


class LLMRoutingPolicyItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    config_json: dict
    created_at: datetime
    updated_at: datetime


class LLMResolveResponse(BaseModel):
    task_type: str
    mode: str
    project_id: UUID | None = None
    source: str
    provider: dict
    model: dict
    policy: dict | None = None
    resolution_meta: dict = Field(default_factory=dict)


class LLMModelConnectivityResponse(BaseModel):
    ok: bool
    message: str
    latency_ms: int | None = None
    model_code: str
    provider_code: str | None = None
    provider_kind: str | None = None
