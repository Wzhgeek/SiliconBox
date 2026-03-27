from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    scenario_type: str
    description: str | None = None
    demo_dataset_code: str | None = None


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    status: str | None = None
    demo_dataset_code: str | None = None


class ProjectItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    scenario_type: str
    status: str
    description: str | None = None
    demo_dataset_code: str | None = None
    created_at: datetime
    updated_at: datetime


class ProjectDetail(ProjectItem):
    document_count: int
    job_count: int
    entity_count: int = 0
    relationship_count: int = 0
    agent_count: int = 0
    simulation_run_count: int = 0
    branch_count: int = 0
    intervention_count: int = 0
    latest_run_summary: dict | None = None
    latest_report_summary: dict | None = None


class ProjectDashboard(BaseModel):
    project: ProjectItem
    counts: dict
    graph_stats: dict
    latest_run: dict | None = None
    latest_round_summary: dict | None = None
    latest_report_summary: dict | None = None
    scenario_template: dict | None = None
    scenario_meta: dict | None = None


class DocumentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    source_type: str
    file_type: str
    storage_path: str
    content_text: str | None = None
    parse_status: str
    parse_error: str | None = None
    meta_json: dict
    created_at: datetime
    updated_at: datetime


class DocumentCreateResponse(BaseModel):
    document_id: UUID
    parse_status: str


class DocumentFileResponse(BaseModel):
    document_id: UUID
    filename: str
    content_type: str
    storage_path: str
    mode: str


class DemoImportRequest(BaseModel):
    demo_dataset_code: str


class JobItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    job_type: str
    status: str
    progress: float
    request_json: dict
    result_json: dict
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
