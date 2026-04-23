from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pydantic import field_validator


_REPORT_TYPE_ALIASES = {
    "simple": "simple",
    "summary": "simple",
    "detailed": "detailed",
    "causal": "detailed",
    "branch_compare": "detailed",
    "intervention": "detailed",
}


def _normalize_report_type(raw: str | None) -> str:
    normalized = str(raw or "simple").strip().lower()
    return _REPORT_TYPE_ALIASES.get(normalized, "simple")


class ReportCreateRequest(BaseModel):
    """报告创建参数。

    simple: 单次 LLM 汇总，适合快速交付。
    detailed: 按 section 分段生成，适合正式分析。
    """

    run_id: UUID
    branch_id: UUID | None = None
    report_type: Literal["simple", "detailed"] = Field(
        default="simple",
        description="报告类型：simple 为单次 LLM 快速报告，detailed 为分 section 详细报告。",
    )
    title: str | None = None
    mode: Literal["fast", "balanced", "deep"] | None = Field(
        default="fast",
        description="LLM 生成模式，越深通常越慢。",
    )

    @field_validator("report_type", mode="before")
    @classmethod
    def normalize_report_type_for_create(cls, value: str | None) -> str:
        return _normalize_report_type(value)


class ReportCreateResponse(BaseModel):
    report_id: UUID
    status: str


class ReportItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    run_id: UUID | None = None
    branch_id: UUID | None = None
    report_type: Literal["simple", "detailed"]
    title: str
    status: str
    report_json: dict
    markdown_content: str | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("report_type", mode="before")
    @classmethod
    def normalize_report_type_for_item(cls, value: str | None) -> str:
        return _normalize_report_type(value)


class ReportChatRequest(BaseModel):
    message: str = Field(min_length=1)
    mode: str | None = "balanced"


class ReportChatResponse(BaseModel):
    answer: str
    citations: list[dict] = Field(default_factory=list)
    source_method: str
