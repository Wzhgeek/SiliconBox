from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field


class ReportCreateRequest(BaseModel):
    run_id: UUID
    branch_id: UUID | None = None
    report_type: str = "summary"
    title: str | None = None
    mode: str | None = "balanced"


class ReportCreateResponse(BaseModel):
    report_id: UUID
    status: str


class ReportItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    run_id: UUID | None = None
    branch_id: UUID | None = None
    report_type: str
    title: str
    status: str
    report_json: dict
    markdown_content: str | None = None
    created_at: datetime
    updated_at: datetime


class ReportChatRequest(BaseModel):
    message: str = Field(min_length=1)
    mode: str | None = "balanced"


class ReportChatResponse(BaseModel):
    answer: str
    citations: list[dict] = Field(default_factory=list)
    source_method: str
