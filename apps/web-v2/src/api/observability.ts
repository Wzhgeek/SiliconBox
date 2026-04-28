/**
 * 可观测性接口（LLM 调用日志、仿真指标、场景错误）+ Health。
 * 端点：/api/v1/observability/* 与 /api/v1/health
 */

import { request } from "./client";
import type {
  HealthResponse,
  LlmCallTrace,
  SimulationMetrics,
  ScenarioConfigError,
  ID,
} from "./types";

export const health = () => request<HealthResponse>("GET", "/health");

/** LLM 调用日志列表（默认最近 400 条，按 created_at 倒序） */
export const listLlmCalls = (limit = 400) =>
  request<LlmCallTrace[]>("GET", "/observability/llm-calls", { query: { limit } });

export const getLlmCall = (traceId: ID) =>
  request<LlmCallTrace>("GET", `/observability/llm-calls/${traceId}`);

/** 仿真各阶段指标 */
export const getSimulationMetrics = (runId: ID) =>
  request<SimulationMetrics>("GET", `/observability/simulations/${runId}/metrics`);

/** 场景配置错误列表 */
export const listScenarioErrors = (limit = 100) =>
  request<ScenarioConfigError[]>("GET", "/observability/scenario-errors", {
    query: { limit },
  });
