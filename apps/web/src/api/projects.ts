/**
 * 项目、文档、抽取、图谱、Job 接口。
 * 端点：/api/v1/projects/* 与 /api/v1/jobs/{job_id}
 */

import { request, upload, getText, triggerDownload, sseStream, type SseHandlers } from "./client";
import type {
  ProjectItem,
  ProjectDetail,
  ProjectCreateRequest,
  ProjectUpdateRequest,
  ProjectDashboard,
  DocumentItem,
  DocumentCreateResponse,
  EntityItem,
  ExtractRequest,
  ExtractResponse,
  TimelineEventItem,
  GraphResponse,
  GraphNode,
  GraphEdge,
  GraphNodeCreateRequest,
  GraphNodeUpdateRequest,
  GraphEdgeCreateRequest,
  GraphEdgeUpdateRequest,
  GraphDiffResponse,
  AgentItem,
  PromoteToAgentRequest,
  JobItem,
  ID,
} from "./types";

/* ============ Project CRUD ============ */

export const listProjects = (cursor?: string, limit = 50) =>
  request<ProjectItem[]>("GET", "/projects", { query: { cursor, limit } });

export const createProject = (payload: ProjectCreateRequest) =>
  request<ProjectItem>("POST", "/projects", { body: payload });

export const getProject = (projectId: ID) =>
  request<ProjectDetail>("GET", `/projects/${projectId}`);

export const updateProject = (projectId: ID, payload: ProjectUpdateRequest) =>
  request<ProjectItem>("PATCH", `/projects/${projectId}`, { body: payload });

export const deleteProject = (projectId: ID) =>
  request<{ project_id: string; status: string }>("DELETE", `/projects/${projectId}`);

export const getDashboard = (projectId: ID) =>
  request<ProjectDashboard>("GET", `/projects/${projectId}/dashboard`);

/* ============ Documents ============ */

export const listDocuments = (projectId: ID) =>
  request<DocumentItem[]>("GET", `/projects/${projectId}/documents`);

export const getDocument = (projectId: ID, documentId: ID) =>
  request<DocumentItem>("GET", `/projects/${projectId}/documents/${documentId}`);

export const uploadDocument = (projectId: ID, file: File) =>
  upload<DocumentCreateResponse>(`/projects/${projectId}/documents`, file);

export const importDemo = (projectId: ID) =>
  request<DocumentCreateResponse>("POST", `/projects/${projectId}/documents/import-demo`);

export const deleteDocument = (projectId: ID, documentId: ID) =>
  request<{ document_id: string; status: string }>(
    "DELETE",
    `/projects/${projectId}/documents/${documentId}`,
  );

/** 拉取文档预览文本（txt/md/json/csv 走 PlainTextResponse） */
export const previewDocumentText = (projectId: ID, documentId: ID) =>
  getText(`/projects/${projectId}/documents/${documentId}/preview`);

/** 触发文档原文件下载（PDF/docx 走 FileResponse） */
export const downloadDocument = (projectId: ID, documentId: ID, fallbackName = "document") =>
  triggerDownload(`/projects/${projectId}/documents/${documentId}/download`, undefined, fallbackName);

/* ============ Extraction ============ */

/** 阻塞式抽取（兼容老接口） */
export const extract = (projectId: ID, payload: ExtractRequest = {}) =>
  request<ExtractResponse>("POST", `/projects/${projectId}/extract`, { body: payload });

/**
 * 流式抽取（推荐）。前端业务流程：
 *   切换到 graph Tab → 清空 timeline 缓存 → 设置 graph 为预览空图 → extractStream(...)
 * 事件：
 *   node_added / edge_added / batch_complete / done / error / end
 *
 * ⚠️ done 后必须重新拉取 listEntities / getGraph / getTimeline，
 *    因为流式预览节点 ID ≠ 数据库最终 ID（uuid5(extract-stream:{name})）。
 */
export const extractStream = (
  projectId: ID,
  payload: ExtractRequest,
  handlers: SseHandlers,
) => sseStream(`/projects/${projectId}/extract/stream`, payload, handlers);

export const listEntities = (projectId: ID, entityType?: string) =>
  request<EntityItem[]>("GET", `/projects/${projectId}/entities`, {
    query: { entity_type: entityType },
  });

export const getTimeline = (projectId: ID) =>
  request<TimelineEventItem[]>("GET", `/projects/${projectId}/timeline`);

/* ============ Graph CRUD ============ */

export const getGraph = (projectId: ID) =>
  request<GraphResponse>("GET", `/projects/${projectId}/graph`);

export const syncGraph = (projectId: ID) =>
  request<GraphResponse>("POST", `/projects/${projectId}/graph/sync`);

export const createGraphNode = (projectId: ID, payload: GraphNodeCreateRequest) =>
  request<GraphNode>("POST", `/projects/${projectId}/graph/nodes`, { body: payload });

export const updateGraphNode = (projectId: ID, nodeId: string, payload: GraphNodeUpdateRequest) =>
  request<GraphNode>("PATCH", `/projects/${projectId}/graph/nodes/${nodeId}`, { body: payload });

export const deleteGraphNode = (projectId: ID, nodeId: string) =>
  request<{ node_id: string; status: string }>(
    "DELETE",
    `/projects/${projectId}/graph/nodes/${nodeId}`,
  );

export const createGraphEdge = (projectId: ID, payload: GraphEdgeCreateRequest) =>
  request<GraphEdge>("POST", `/projects/${projectId}/graph/edges`, { body: payload });

export const updateGraphEdge = (projectId: ID, edgeId: string, payload: GraphEdgeUpdateRequest) =>
  request<GraphEdge>("PATCH", `/projects/${projectId}/graph/edges/${edgeId}`, { body: payload });

export const deleteGraphEdge = (projectId: ID, edgeId: string) =>
  request<{ edge_id: string; status: string }>(
    "DELETE",
    `/projects/${projectId}/graph/edges/${edgeId}`,
  );

/** 节点提升为 Agent（点击图谱中 person 节点的入口） */
export const promoteGraphNodeToAgent = (
  projectId: ID,
  nodeId: string,
  payload: PromoteToAgentRequest,
) =>
  request<AgentItem>("POST", `/projects/${projectId}/graph/nodes/${nodeId}/promote-to-agent`, {
    body: payload,
  });

/* ============ Simulation Graph (回放/对比) ============ */

export const getSimulationGraph = (projectId: ID, runId: ID) =>
  request<GraphResponse>("GET", `/projects/${projectId}/simulations/${runId}/graph`);

export const getSimulationRoundGraph = (projectId: ID, runId: ID, roundNo: number) =>
  request<GraphResponse>(
    "GET",
    `/projects/${projectId}/simulations/${runId}/graph/rounds/${roundNo}`,
  );

export const getSimulationGraphDiff = (projectId: ID, runId: ID, fromRound: number, toRound: number) =>
  request<GraphDiffResponse>(
    "GET",
    `/projects/${projectId}/simulations/${runId}/graph/diff`,
    { query: { from_round: fromRound, to_round: toRound } },
  );

/* ============ Job ============ */

export const getJob = (jobId: ID) => request<JobItem>("GET", `/jobs/${jobId}`);
