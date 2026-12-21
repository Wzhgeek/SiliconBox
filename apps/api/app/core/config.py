import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parents[4] / ".env"


class Settings(BaseSettings):
    app_name: str = "Silicon Sandbox API"
    # TEST-ONLY: APP_ENV=test disables API-key authentication for automated
    # tests (the explicit bypass in app.core.auth).  Never use it in a deployed
    # environment; every other value enforces the fail-closed key boundary.
    app_env: str = "local"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_debug: bool = True

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "silicon_sandbox"
    postgres_user: str = "silicon"
    postgres_password: str = "silicon_local_pwd"
    db_bootstrap_schema: bool | None = None
    db_apply_schema_patches: bool | None = None

    neo4j_host: str = "localhost"
    neo4j_bolt_port: int = 7687
    neo4j_http_port: int = 7474
    neo4j_user: str = "neo4j"
    neo4j_password: str = "neo4j_local_pwd"
    neo4j_db: str = "neo4j"

    # DEPRECATED: extraction_provider is no longer read at runtime.
    # Extraction always uses LLM. This field exists only for .env backward compatibility.
    extraction_provider: str = "llm"
    llm_provider_name: str = "openai_compatible"
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_fast_model: str | None = None
    llm_reasoning_model: str | None = None
    llm_extract_model: str | None = None
    # 与图谱抽取并行的「时间线子任务」默认模型；未配置则回退 reasoning / extract
    llm_timeline_model: str | None = None
    # agents/init 专用；未配置则回退 reasoning
    llm_agent_init_model: str | None = None
    llm_simulation_model: str | None = None
    llm_reflection_model: str | None = None
    llm_graph_judge_model: str | None = None
    llm_report_model: str | None = None
    llm_chat_model: str | None = None
    llm_dialogue_model: str | None = None
    llm_timeout_seconds: int = 20
    # 抽取图谱单次 LLM 调用往往返回大段 JSON，易超过默认 llm_timeout_seconds
    llm_extract_timeout_seconds: int = 180
    # 仿真推演全链路（plan/decision/reflection/dialogue/graph_judge）超时
    llm_simulation_timeout_seconds: int = 180
    llm_max_retries: int = 1
    # 单次请求合并的文档篇数；常见「少量中等文档」可一次问完，极多篇再改小或调上下文
    llm_extract_batch_size: int = 32
    llm_document_snippet_chars: int = 4200
    # 抽取专用正文截断略短于全量，利于加速与压缩输出（仍完全走 LLM）
    llm_extract_snippet_chars: int = 3600
    llm_providers_json: dict[str, dict[str, Any]] = {}
    llm_task_provider_map_json: dict[str, str] = {}
    cors_allow_origins: list[str] = ["http://127.0.0.1:3000", "http://localhost:3000"]
    # Shared API key for the protected API boundary.  Clients send it as
    # ``X-API-Key: <key>`` or ``Authorization: Bearer <key>``; the ``api_key``
    # query parameter is NOT accepted (URLs leak into logs/history).
    # Missing/empty/whitespace-only => fail closed for every APP_ENV other than
    # "test": protected requests receive 503 AUTH_NOT_CONFIGURED (never allow).
    # Keep the value out of source control and logs; configure via environment.
    app_api_key: str | None = None

    # Stage-0 gate for the additive industrial decision drill module.
    industry_module_enabled: bool = True

    sim_incremental_snapshot: bool = True
    sim_max_rounds: int = 30

    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        enable_decoding=False,
    )

    @property
    def postgres_dsn(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def should_bootstrap_schema(self) -> bool:
        if self.db_bootstrap_schema is not None:
            return self.db_bootstrap_schema
        return self.app_env.lower() == "local"

    @property
    def should_apply_schema_patches(self) -> bool:
        if self.db_apply_schema_patches is not None:
            return self.db_apply_schema_patches
        return self.app_env.lower() == "local"

    @property
    def neo4j_uri(self) -> str:
        return f"bolt://{self.neo4j_host}:{self.neo4j_bolt_port}"

    @field_validator("cors_allow_origins", mode="before")
    @classmethod
    def parse_cors_allow_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("llm_providers_json", "llm_task_provider_map_json", mode="before")
    @classmethod
    def parse_json_dict(cls, value: str | dict[str, Any] | None) -> dict[str, Any]:
        if value in (None, "", {}):
            return {}
        if isinstance(value, str):
            return json.loads(value)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
