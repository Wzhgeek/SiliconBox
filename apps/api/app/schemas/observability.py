from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict


class ObservabilityBaseModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=())


class LLMCallTraceItem(ObservabilityBaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    project_id: UUID | None = None
    run_id: UUID | None = None
    report_id: UUID | None = None
    job_id: UUID | None = None
    task_type: str
    mode: str
    provider_code: str | None = None
    model_code: str | None = None
    source_method: str | None = None
    latency_ms: int
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    cache_hit: bool
    fallback_used: bool
    status: str
    error_code: str | None = None
    error_message: str | None = None
    meta_json: dict
    created_at: datetime


class SimulationRunMetricItem(ObservabilityBaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    run_id: UUID
    decision_phase_ms: int
    rule_phase_ms: int
    interaction_phase_ms: int
    event_phase_ms: int
    graph_judge_phase_ms: int
    state_update_phase_ms: int
    report_build_ms: int
    graph_update_source_counts: dict
    fallback_counts: dict
    created_at: datetime


class ScenarioConfigErrorItem(ObservabilityBaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    scenario_id: UUID | None = None
    scenario_type: str
    code: str
    message: str
    field_errors: list
    created_at: datetime
