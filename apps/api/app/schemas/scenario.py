from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field


class ScenarioDefinitionCreateRequest(BaseModel):
    scenario_type: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    enabled: bool = True
    config_json: dict = Field(default_factory=dict)


class ScenarioDefinitionUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    enabled: bool | None = None
    config_json: dict | None = None


class ScenarioDefinitionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_type: str
    display_name: str
    description: str | None = None
    enabled: bool
    version_no: int
    config_json: dict
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ScenarioValidationResult(BaseModel):
    valid: bool
    scenario_id: UUID | None = None
    scenario_type: str
    version_no: int | None = None
    field_errors: list[dict] = Field(default_factory=list)


class ScenarioPublishResponse(BaseModel):
    scenario_id: UUID
    scenario_type: str
    version_no: int
    published_at: datetime | None = None


class ScenarioRoleTemplateCreateRequest(BaseModel):
    role_type: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    entity_match_rules: dict = Field(default_factory=dict)
    config_json: dict = Field(default_factory=dict)


class ScenarioRoleTemplateUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    entity_match_rules: dict | None = None
    config_json: dict | None = None


class ScenarioRoleTemplateItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_id: UUID
    role_type: str
    display_name: str
    entity_match_rules: dict
    config_json: dict
    created_at: datetime
    updated_at: datetime


class ScenarioRuleConfigCreateRequest(BaseModel):
    config_json: dict = Field(default_factory=dict)


class ScenarioRuleConfigUpdateRequest(BaseModel):
    config_json: dict | None = None


class ScenarioRuleConfigItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_id: UUID
    config_json: dict
    created_at: datetime
    updated_at: datetime


class ScenarioInteractionTemplateCreateRequest(BaseModel):
    template_code: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    config_json: dict = Field(default_factory=dict)


class ScenarioInteractionTemplateUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    config_json: dict | None = None


class ScenarioInteractionTemplateItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_id: UUID
    template_code: str
    display_name: str
    config_json: dict
    created_at: datetime
    updated_at: datetime


class ScenarioGraphPolicyCreateRequest(BaseModel):
    policy_code: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    config_json: dict = Field(default_factory=dict)


class ScenarioGraphPolicyUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    config_json: dict | None = None


class ScenarioGraphPolicyItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_id: UUID
    policy_code: str
    display_name: str
    config_json: dict
    created_at: datetime
    updated_at: datetime


class ScenarioReportTemplateCreateRequest(BaseModel):
    template_code: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    config_json: dict = Field(default_factory=dict)


class ScenarioReportTemplateUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    config_json: dict | None = None


class ScenarioReportTemplateItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_id: UUID
    template_code: str
    display_name: str
    config_json: dict
    created_at: datetime
    updated_at: datetime
