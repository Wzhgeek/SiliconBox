/**
 * API 客户端 - 统一封装后端接口调用
 */

/** 开发环境通过 Next.js rewrite 代理，生产环境直连后端 */
const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "/api/v1";

/** 通用响应结构 */
interface ApiResponse<T> {
  code: number;
  message: string;
  data: T;
}

/** 通用请求方法 */
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "unknown error");
    throw new Error(`API ${res.status}: ${text}`);
  }
  const json: ApiResponse<T> = await res.json();
  return json.data;
}

/* ========== 类型定义 ========== */

export interface Project {
  id: string;
  code: string;
  name: string;
  scenario_type: string;
  status: string;
  description: string | null;
  demo_dataset_code: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectDetail extends Project {
  document_count: number;
  job_count: number;
}

export interface DocumentItem {
  id: string;
  project_id: string;
  name: string;
  source_type: string;
  file_type: string;
  parse_status: string;
  content_text: string | null;
  created_at: string;
}

export interface EntityItem {
  id: string;
  entity_code: string;
  entity_type: string;
  name: string;
  summary: string | null;
  attrs_json: Record<string, unknown>;
  confidence_score: number | null;
}

export interface GraphNode {
  id: string;
  label: string;
  type: string;
  attrs: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  weight: number | null;
  attrs?: Record<string, unknown>;
}

export interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: { node_count: number; edge_count: number };
  metadata?: Record<string, unknown>;
}

export interface TimelineEvent {
  id: string;
  event_code: string;
  event_type: string;
  title: string;
  description: string | null;
  happened_at_label: string | null;
  round_no: number | null;
  importance_score: number | null;
  related_entity_ids: string[];
  payload_json?: Record<string, unknown>;
}

export interface AgentItem {
  id: string;
  entity_id: string;
  role_type: string;
  status: string;
  goals_json: string[];
  beliefs_json: string[];
  traits_json: string[];
  persona_json: Record<string, unknown>;
}

export interface SimulationRun {
  id: string;
  run_name: string;
  status: string;
  current_round: number;
  max_rounds: number;
  scenario_type: string;
  config_json: Record<string, unknown>;
  summary_json: Record<string, unknown>;
  created_at: string;
}

export interface WorldState {
  id: string;
  round_no: number;
  snapshot_json: Record<string, unknown>;
}

/** 轮次数据 */
export interface SimulationRound {
  round_no: number;
  state: WorldState | null;
  events: TimelineEvent[];
}

/** SSE 流式推演事件 */
export interface SSEEvent {
  type: string;
  [key: string]: unknown;
}

export interface BranchItem {
  id: string;
  branch_name: string;
  trigger_type: string;
  trigger_round_no: number;
  trigger_reason: string | null;
  probability_score: number | null;
  risk_score: number | null;
  branch_status: string;
  branch_summary: Record<string, unknown>;
}

export interface InterventionItem {
  id: string;
  intervention_type: string;
  title: string;
  raw_input: string;
  status: string;
  target_round_no: number | null;
}

/* ========== API 方法 ========== */

/** 项目 */
export const api = {
  // 项目管理
  listProjects: () => request<Project[]>("/projects"),
  getProject: (id: string) => request<ProjectDetail>(`/projects/${id}`),
  createProject: (data: { name: string; scenario_type: string; description?: string; demo_dataset_code?: string }) =>
    request<Project>("/projects", { method: "POST", body: JSON.stringify(data) }),

  // 文档
  listDocuments: (projectId: string) => request<DocumentItem[]>(`/projects/${projectId}/documents`),
  importDemo: (projectId: string, code: string) =>
    request<{ document_id: string; parse_status: string }>(`/projects/${projectId}/documents/import-demo`, {
      method: "POST",
      body: JSON.stringify({ demo_dataset_code: code }),
    }),

  // 抽取
  extract: (projectId: string, provider?: string) =>
    request<{ job_id: string; entity_count: number; relationship_count: number; timeline_event_count: number }>(
      `/projects/${projectId}/extract`,
      { method: "POST", body: JSON.stringify({ provider }) },
    ),

  // 图谱
  getGraph: (projectId: string) => request<GraphData>(`/projects/${projectId}/graph`),
  listEntities: (projectId: string) => request<EntityItem[]>(`/projects/${projectId}/entities`),
  getTimeline: (projectId: string) => request<TimelineEvent[]>(`/projects/${projectId}/timeline`),

  // Agent
  initAgents: (projectId: string) =>
    request<{ agent_count: number; roles: string[] }>(`/projects/${projectId}/agents/init`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  listAgents: (projectId: string) => request<AgentItem[]>(`/projects/${projectId}/agents`),

  // 模拟
  createSimulation: (projectId: string, data: { run_name?: string; max_rounds?: number }) =>
    request<{ run_id: string; status: string; current_round: number; total_events: number }>(
      `/projects/${projectId}/simulations`,
      { method: "POST", body: JSON.stringify(data) },
    ),
  getSimulation: (projectId: string, runId: string) =>
    request<{ run: SimulationRun; states: WorldState[]; events: TimelineEvent[] }>(
      `/projects/${projectId}/simulations/${runId}`,
    ),

  // 轮次查询
  listRounds: (projectId: string, runId: string) =>
    request<{ run: SimulationRun; rounds: SimulationRound[] }>(
      `/projects/${projectId}/simulations/${runId}/rounds`,
    ),
  getRound: (projectId: string, runId: string, roundNo: number) =>
    request<{ run: SimulationRun; round: SimulationRound }>(
      `/projects/${projectId}/simulations/${runId}/rounds/${roundNo}`,
    ),

  // 推演图谱
  getSimulationGraph: (projectId: string, runId: string) =>
    request<GraphData>(`/projects/${projectId}/simulations/${runId}/graph`),
  getSimulationRoundGraph: (projectId: string, runId: string, roundNo: number) =>
    request<GraphData>(`/projects/${projectId}/simulations/${runId}/graph/rounds/${roundNo}`),

  /** 流式推演（SSE），返回 EventSource 风格的回调控制 */
  streamSimulation: (
    projectId: string,
    data: { run_name?: string; max_rounds?: number },
    onEvent: (event: SSEEvent) => void,
    onDone: () => void,
    onError: (err: Error) => void,
  ): (() => void) => {
    const controller = new AbortController();
    fetch(`${API_BASE}/projects/${projectId}/simulations/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
      signal: controller.signal,
    })
      .then(async (res) => {
        if (!res.ok) throw new Error(`SSE ${res.status}`);
        const reader = res.body?.getReader();
        if (!reader) throw new Error("无法读取流");
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";
          let eventType = "message";
          for (const line of lines) {
            if (line.startsWith("event: ")) {
              eventType = line.slice(7).trim();
            } else if (line.startsWith("data: ")) {
              try {
                const parsed = JSON.parse(line.slice(6));
                onEvent({ ...parsed, type: eventType });
              } catch { /* 忽略解析错误 */ }
              eventType = "message";
            }
          }
        }
        onDone();
      })
      .catch((err) => {
        if (err.name !== "AbortError") onError(err);
      });
    return () => controller.abort();
  },

  // 干预与分支
  createIntervention: (projectId: string, data: {
    run_id: string; target_round_no?: number; intervention_type: string; title: string; raw_input: string;
  }) =>
    request<{ intervention_id: string; status: string }>(`/projects/${projectId}/interventions`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  applyIntervention: (projectId: string, interventionId: string, data: { new_run_name?: string; max_rounds?: number }) =>
    request<{ branch_id: string; run_id: string; status: string }>(
      `/projects/${projectId}/interventions/${interventionId}/apply`,
      { method: "POST", body: JSON.stringify(data) },
    ),
  listInterventions: (projectId: string) => request<InterventionItem[]>(`/projects/${projectId}/interventions`),
  listBranches: (projectId: string, runId?: string) =>
    request<BranchItem[]>(`/projects/${projectId}/branches${runId ? `?run_id=${runId}` : ""}`),
};
