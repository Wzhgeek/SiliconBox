/**
 * 仿真、轮次、分支、干预、Agent 交互矩阵接口。
 * 端点：/api/v1/projects/{pid}/simulations/* 与 /interventions/* 与 /branches
 */

import { request, sseStream, type SseHandlers } from "./client";
import type {
  SimulationCreateRequest,
  SimulationCreateResponse,
  SimulationRunItem,
  SimulationRunUpdateRequest,
  SimulationDetailResponse,
  SimulationRoundsResponse,
  SimulationRoundDetailResponse,
  AgentInteractions,
  BranchItem,
  InterventionItem,
  InterventionCreateRequest,
  InterventionCreateResponse,
  InterventionApplyRequest,
  InterventionApplyResponse,
  ID,
} from "./types";

/* ============ 仿真主流程 ============ */

/** 阻塞式创建仿真（兼容老接口） */
export const createSimulation = (projectId: ID, payload: SimulationCreateRequest = {}) =>
  request<SimulationCreateResponse>("POST", `/projects/${projectId}/simulations`, { body: payload });

/**
 * 流式仿真（推荐）。事件：
 *   simulation_started / round_started / decision_results / round_completed
 *   / simulation_result / error / end
 *
 * 收到 round_completed 后：
 *   读取 event.state.graph_snapshot → 转 GraphData → 与上一轮 diff
 *   → 得到 nodesAdded / edgesAdded → 更新 evolution 面板
 *
 * 收到 simulation_result 后才能拿到最终 run_id，
 *   再调用 getSimulation / listSimulations / 自动建报告。
 */
export const streamSimulation = (
  projectId: ID,
  payload: SimulationCreateRequest,
  handlers: SseHandlers,
) =>
  sseStream(
    `/projects/${projectId}/simulations/stream`,
    payload,
    handlers,
  );

export const listSimulations = (projectId: ID, limit = 50) =>
  request<SimulationRunItem[]>("GET", `/projects/${projectId}/simulations`, {
    query: { limit },
  });

export const getSimulation = (projectId: ID, runId: ID) =>
  request<SimulationDetailResponse>("GET", `/projects/${projectId}/simulations/${runId}`);

export const updateSimulation = (
  projectId: ID,
  runId: ID,
  payload: SimulationRunUpdateRequest,
) =>
  request<SimulationRunItem>("PATCH", `/projects/${projectId}/simulations/${runId}`, {
    body: payload,
  });

export const deleteSimulation = (projectId: ID, runId: ID) =>
  request<{ run_id: string; status: string }>(
    "DELETE",
    `/projects/${projectId}/simulations/${runId}`,
  );

/* ============ 轮次回放 ============ */

export const listRounds = (projectId: ID, runId: ID) =>
  request<SimulationRoundsResponse>(
    "GET",
    `/projects/${projectId}/simulations/${runId}/rounds`,
  );

export const getRoundDetail = (projectId: ID, runId: ID, roundNo: number) =>
  request<SimulationRoundDetailResponse>(
    "GET",
    `/projects/${projectId}/simulations/${runId}/rounds/${roundNo}`,
  );

/* ============ Agent 交互矩阵 ============ */

export const getAgentInteractions = (projectId: ID, runId: ID) =>
  request<AgentInteractions>(
    "GET",
    `/projects/${projectId}/simulations/${runId}/agent-interactions`,
  );

/* ============ Branch / Intervention ============ */

export const listBranches = (projectId: ID, runId?: ID) =>
  request<BranchItem[]>("GET", `/projects/${projectId}/branches`, {
    query: runId ? { run_id: runId } : undefined,
  });

export const listInterventions = (projectId: ID) =>
  request<InterventionItem[]>("GET", `/projects/${projectId}/interventions`);

export const createIntervention = (projectId: ID, payload: InterventionCreateRequest) =>
  request<InterventionCreateResponse>("POST", `/projects/${projectId}/interventions`, {
    body: payload,
  });

export const applyIntervention = (
  projectId: ID,
  interventionId: ID,
  payload: InterventionApplyRequest = {},
) =>
  request<InterventionApplyResponse>(
    "POST",
    `/projects/${projectId}/interventions/${interventionId}/apply`,
    { body: payload },
  );
