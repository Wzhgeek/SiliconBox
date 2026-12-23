const API_BASE = import.meta.env.VITE_API_BASE || "/api/v1";
const API_KEY = import.meta.env.VITE_API_KEY as string | undefined;

/** 统一注入鉴权头（仅当配置 VITE_API_KEY 时） */
function authHeaders(): Record<string, string> {
  return API_KEY ? { "X-API-Key": API_KEY } : {};
}

interface ApiResponse<T> { code: number; message: string; data: T }

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function pickFirstStringField(value: unknown, keys: string[]): string | null {
  if (!isRecord(value)) return null;
  for (const key of keys) {
    const candidate = value[key];
    if (typeof candidate === "string" && candidate.trim()) {
      return candidate;
    }
  }
  return null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...init?.headers,
    },
  });
  if (!res.ok) {
    const txt = await res.text().catch(() => "unknown");
    throw new Error(`API ${res.status}: ${txt}`);
  }
  const json: ApiResponse<T> = await res.json();
  if (json.code !== 0) throw new Error(json.message);
  return json.data;
}

async function upload<T>(path: string, form: FormData): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { ...authHeaders() },
    body: form,
  });
  if (!res.ok) throw new Error(`Upload ${res.status}`);
  const json: ApiResponse<T> = await res.json();
  return json.data;
}

/* ── SSE streaming helpers (POST-based) ── */

export function graphSnapshotToGraphData(snapshot: Record<string, unknown>): GraphData {
  const nodes = (snapshot.nodes as GraphNode[]) || [];
  const edges = (snapshot.edges as GraphEdge[]) || [];
  return { nodes, edges, stats: { node_count: nodes.length, edge_count: edges.length } };
}

async function* streamSimulationSSE(
  pid: string,
  body: Record<string, unknown>,
  signal: AbortSignal,
): AsyncGenerator<Record<string, unknown>> {
  const response = await fetch(`${API_BASE}/projects/${pid}/simulations/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    const txt = await response.text().catch(() => "unknown");
    throw new Error(`Simulation SSE ${response.status}: ${txt}`);
  }
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      if (signal.aborted) { reader.cancel().catch(() => {}); break; }
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";

      for (const part of parts) {
        if (!part.trim()) continue;
        const lines = part.split("\n");
        let eventType = "message";
        let dataStr = "";
        for (const line of lines) {
          if (line.startsWith("event: ")) eventType = line.slice(7);
          else if (line.startsWith("data: ")) dataStr = line.slice(6);
        }
        if (dataStr) {
          try {
            const parsed = JSON.parse(dataStr) as Record<string, unknown>;
            yield { ...parsed, _event_type: eventType };
          } catch { /* skip malformed SSE data */ }
        }
      }
    }
  } finally {
    reader.cancel().catch(() => {});
  }
}

/* ── Types ── */

export interface Project {
  id: string; code: string; name: string; scenario_type: string;
  status: string; description: string | null;
  created_at: string; updated_at: string;
}
export interface ProjectDetail extends Project { document_count: number; job_count: number }
export interface ProjectDashboard { [k: string]: unknown }
export type LLMMode = "fast" | "balanced" | "deep";

export interface DocumentItem {
  id: string; project_id: string; name: string; source_type: string;
  file_type: string; storage_path: string; content_text: string | null;
  parse_status: string; parse_error: string | null; meta_json: Record<string, unknown>;
  created_at: string; updated_at: string;
}

export interface EntityItem {
  id: string; project_id: string; entity_code: string; entity_type: string;
  name: string; summary: string | null; description: string | null;
  attrs_json: Record<string, unknown>; confidence_score: number | null;
  source_document_ids: string[]; created_at: string; updated_at: string;
}

export interface GraphNode { id: string; label: string; type: string; attrs: Record<string, unknown> }
export interface GraphEdge { id: string; source: string; target: string; type: string; weight: number | null; attrs: Record<string, unknown> }
export interface GraphData { nodes: GraphNode[]; edges: GraphEdge[]; stats: Record<string, number>; metadata?: Record<string, unknown> }

export type ExtractStreamEvent =
  | { type: "progress"; batch_index: number; total_batches: number; graph: GraphData }
  | { type: "node_added"; node: GraphNode }
  | { type: "edge_added"; edge: GraphEdge }
  | { type: "batch_complete"; batch_index: number; total_batches: number; nodes_added: number; edges_added: number }
  | {
      type: "done";
      job_id: string;
      status: string;
      provider: string;
      entity_count: number;
      relationship_count: number;
      timeline_event_count: number;
    }
  | { type: "error"; message: string };

export interface TimelineEvent {
  id: string; event_code: string; event_type: string; title: string;
  description: string | null; happened_at_label: string | null;
  round_no: number | null; importance_score: number | null;
  related_entity_ids: string[];
}

export interface AgentItem {
  id: string; project_id: string; entity_id: string; role_type: string;
  status: string; goals_json: unknown[]; beliefs_json: unknown[];
  traits_json: unknown[]; knowledge_scope_json: unknown[];
  relations_json: unknown[]; action_space_json: unknown[];
  persona_json: Record<string, unknown>; init_source: string;
  created_at: string; updated_at: string;
}

export interface AgentDetailResponse {
  agent: AgentItem; entity_name: string | null;
  latest_state: Record<string, unknown>; memory_view: Record<string, unknown>;
  beliefs_view: Record<string, unknown>; trajectory: { round_no: number; selected_action: string | null; pressure_level: number | null; knowledge_score: number | null }[];
}

export interface SimulationRun {
  id: string; run_name: string; status: string;
  current_round: number; max_rounds: number; summary_json: Record<string, unknown>;
  created_at?: string;
}

export interface SimulationDetailResponse {
  run: SimulationRun; states: { id: string; round_no: number; snapshot_json: Record<string, unknown> }[];
  events: TimelineEvent[];
  round_summaries?: Array<Record<string, unknown>>;
}

export interface SimulationRoundGraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: Record<string, number>;
  metadata?: Record<string, unknown>;
}

/* ── Trust / 可信度 (iteration 01) ── */

export type TrustCheckStatus = "pass" | "warn" | "fail";
export type TrustCompletenessStatus = "traced" | "partial" | "insufficient";

export interface TrustRunInfo {
  run_name: string;
  status: string;
  scenario_type: string;
  current_round: number;
  max_rounds: number;
  stop_reason: string | null;
  scenario_id: string | null;
  scenario_version_no: number | null;
  parent_run_id: string | null;
  based_on_branch_id: string | null;
}

export interface TrustWorldState {
  id: string;
  round_no: number;
  state_hash: string | null;
  is_checkpoint: boolean;
}

export interface TrustModelCallSummary {
  total: number;
  succeeded: number;
  fallback_used: number;
  providers: string[];
  models: string[];
  total_tokens: number;
}

export interface TrustReproducibility {
  config_fingerprint: string;
  scenario_snapshot_present: boolean;
  world_states: TrustWorldState[];
  model_calls: TrustModelCallSummary;
  input_document_count: number;
  /** 项目级上下文标记：input_document_count 是项目当前材料数，不是本次运行冻结的输入数。 */
  input_document_scope?: "project";
}

export interface TrustReportItem {
  id: string;
  title: string;
  status: string;
  report_type: string;
  citation_count: number;
  event_citations_mapped: number;
  has_generation_metrics: boolean;
}

export interface TrustBranchItem {
  id: string;
  branch_name: string;
  probability_score: number | null;
  risk_score: number | null;
  has_evidence_reference: boolean;
}

export interface TrustCheckItem {
  code: string;
  label: string;
  status: TrustCheckStatus;
  detail: string;
}

export interface TrustGapItem {
  code: string;
  severity: string;
  title: string;
  detail: string;
}

export interface TrustCompleteness {
  status: TrustCompletenessStatus;
  passed: number;
  total: number;
  label: string;
}

export interface TrustSnapshot {
  schema_version: string;
  generated_at: string;
  project_id: string;
  run_id: string;
  run: TrustRunInfo;
  reproducibility: TrustReproducibility;
  reports: TrustReportItem[];
  branches: TrustBranchItem[];
  event_count: number;
  timeline_event_ids: string[];
  checks: TrustCheckItem[];
  gaps: TrustGapItem[];
  completeness: TrustCompleteness;
  disclaimer: string;
}

export interface BranchItem {
  id: string; project_id: string; run_id: string;
  parent_branch_id: string | null; branch_name: string;
  trigger_type: string; trigger_round_no: number;
  trigger_reason: string | null; probability_score: number | null;
  risk_score: number | null; branch_status: string;
  branch_summary: Record<string, unknown>; created_at: string;
}

export interface InterventionItem {
  id: string; project_id: string; run_id: string | null;
  intervention_type: string; title: string; raw_input: string;
  normalized_json: Record<string, unknown>; impact_scope_json: Record<string, unknown>;
  status: string; target_round_no: number | null;
  created_at: string; applied_at: string | null;
}

export interface ReportItem {
  id: string; project_id: string; run_id?: string; scenario_id?: string;
  report_type: "simple" | "detailed"; title: string; status: string;
  report_json: Record<string, unknown>;
  markdown_content: string | null;
  content_md: string | null; content_json: Record<string, unknown>;
  meta_json: Record<string, unknown>; created_at: string; updated_at: string;
}

export interface ReportChatResponse {
  answer: string;
  citations: Array<Record<string, unknown>>;
  source_method: string;
}

export type ReportChatStreamEvent =
  | { type: "token"; text: string }
  | { type: "done"; citations: Array<Record<string, unknown>>; source_method: string }
  | { type: "error"; message: string };

export interface LLMProviderItem {
  id: string; provider_code: string; display_name: string;
  provider_kind: string;
  transport_kind: string;
  endpoint_type: string;
  base_url: string | null;
  api_key_masked: string | null; enabled: boolean;
  health_status: string;
  config_json: Record<string, unknown>; created_at: string; updated_at: string;
}

export interface LLMModelItem {
  id: string; provider_id: string | null; model_code: string;
  /** 覆盖供应商 Base URL；空则继承供应商 */
  base_url?: string | null;
  /** 仅列表展示脱敏；写入请用 PATCH 传 api_key */
  api_key_masked?: string | null;
  display_name: string; model_family: string | null;
  upstream_display_name?: string | null;
  upstream_model_id?: string | null;
  context_window: number | null; enabled: boolean;
  capabilities_json: Record<string, unknown>;
  tags_json: unknown[];
  config_json: Record<string, unknown>; created_at: string; updated_at: string;
}

export interface LLMModelCatalogItem {
  id: string;
  provider_id: string;
  model_code: string;
  display_name: string;
  model_family: string | null;
  context_window: number | null;
  enabled: boolean;
  capabilities_json: Record<string, unknown>;
  pricing_json: Record<string, unknown>;
  source_meta_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface LLMProviderModelDiscoverResult {
  provider_id: string;
  provider_code: string;
  discovered_total: number;
  imported_count: number;
  updated_count: number;
  models: Array<{
    model_code: string;
    display_name: string;
    model_family: string | null;
    context_window: number | null;
  }>;
}

export interface LLMModelConnectivityResult {
  ok: boolean;
  message: string;
  latency_ms: number | null;
  model_code: string;
  provider_code: string | null;
  provider_kind: string | null;
}

export interface LLMRoutingPolicyItem {
  id: string; policy_code: string; name: string;
  task_type: string; mode: string;
  project_id: string | null; provider_id: string | null; model_id: string | null;
  action_type: string;
  enabled: boolean; priority: number;
  config_json: Record<string, unknown>; created_at: string; updated_at: string;
}

export interface LLMRoutingCandidateItem {
  id: string;
  policy_id: string;
  order_no: number;
  provider_id: string | null;
  model_id: string | null;
  enabled: boolean;
  config_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface LLMResolveResponse {
  task_type: string;
  mode: string;
  project_id: string | null;
  source: string;
  action_type: string;
  provider: Record<string, unknown>;
  model: Record<string, unknown>;
  policy: Record<string, unknown> | null;
  candidates: Array<Record<string, unknown>>;
  resolution_meta: Record<string, unknown>;
}

export interface LLMResolvePreviewResponse {
  task_type: string;
  mode: string;
  project_id: string | null;
  matched_policies: Array<Record<string, unknown>>;
  selected_policy: Record<string, unknown> | null;
  action_type: string;
  candidates: Array<Record<string, unknown>>;
  fallback: Record<string, unknown>;
}

export interface LLMCallTraceItem {
  id: string; project_id: string | null; run_id: string | null;
  task_type: string; mode: string;
  provider_code: string | null; model_code: string | null;
  latency_ms: number; prompt_tokens: number | null;
  completion_tokens: number | null; total_tokens: number | null;
  cache_hit: boolean; fallback_used: boolean;
  status: string; error_message: string | null;
  meta_json: Record<string, unknown>; created_at: string;
}

export interface ScenarioItem {
  id: string;
  scenario_type: string;
  display_name: string;
  description: string | null;
  enabled: boolean;
  version_no: number;
  config_json: Record<string, unknown>;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ScenarioRoleTemplateItem {
  id: string;
  scenario_id: string;
  role_type: string;
  display_name: string;
  entity_match_rules: Record<string, unknown>;
  config_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ScenarioRuleConfigItem {
  id: string;
  scenario_id: string;
  config_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ScenarioInteractionTemplateItem {
  id: string;
  scenario_id: string;
  template_code: string;
  display_name: string;
  config_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ScenarioGraphPolicyItem {
  id: string;
  scenario_id: string;
  policy_code: string;
  display_name: string;
  config_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ScenarioReportTemplateItem {
  id: string;
  scenario_id: string;
  template_code: string;
  display_name: string;
  config_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface JobItem {
  id: string; project_id: string; job_type: string;
  status: string; progress: number;
  request_json: Record<string, unknown>; result_json: Record<string, unknown>;
  error_message: string | null;
  started_at: string | null; finished_at: string | null; created_at: string;
}

/* ── API ── */

export const api = {
  health: () => request<{ status: string }>("/health"),

  // Projects
  listProjects: () => request<Project[]>("/projects"),
  createProject: (d: { name: string; scenario_type: string; description?: string }) =>
    request<Project>("/projects", { method: "POST", body: JSON.stringify(d) }),
  getProject: (id: string) => request<ProjectDetail>(`/projects/${id}`),
  updateProject: (id: string, d: Partial<Project>) =>
    request<Project>(`/projects/${id}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteProject: (id: string) => request<Record<string, string>>(`/projects/${id}`, { method: "DELETE" }),
  getDashboard: (id: string) => request<ProjectDashboard>(`/projects/${id}/dashboard`),

  // Documents
  listDocuments: (pid: string) => request<DocumentItem[]>(`/projects/${pid}/documents`),
  getDocument: (pid: string, did: string) => request<DocumentItem>(`/projects/${pid}/documents/${did}`),
  deleteDocument: (pid: string, did: string) =>
    request<{ document_id: string; status: string }>(`/projects/${pid}/documents/${did}`, { method: "DELETE" }),
  uploadDocument: (pid: string, file: File, name?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (name) form.append("name", name);
    return upload<{ document_id: string; parse_status: string }>(`/projects/${pid}/documents`, form);
  },
  importDemo: (pid: string) =>
    request<{ document_id: string; parse_status: string }>(`/projects/${pid}/documents/import-demo`, {
      method: "POST",
    }),

  // Extract（支持数量上限，未传时后端默认 20）
  extract: (
    pid: string,
    opts?: {
      provider?: string;
      mode?: string;
      max_entities?: number;
      max_relationships?: number;
      max_timeline_events?: number;
    },
  ) =>
    request<{ job_id: string; status: string; provider: string; entity_count: number; relationship_count: number; timeline_event_count: number }>(
      `/projects/${pid}/extract`, { method: "POST", body: JSON.stringify(opts ?? {}) }),

  /**
   * 抽取 SSE：progress 携带逐步合并的预览图；done 后数据已写入库。
   */
  extractStream: async (
    pid: string,
    opts: {
      max_entities?: number;
      max_relationships?: number;
      max_timeline_events?: number;
      mode?: string;
    },
    onEvent: (e: ExtractStreamEvent) => void,
  ): Promise<void> => {
    const res = await fetch(`${API_BASE}/projects/${pid}/extract/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream", ...authHeaders() },
      body: JSON.stringify(opts),
    });
    if (!res.ok) {
      const txt = await res.text().catch(() => "unknown");
      throw new Error(`extract/stream ${res.status}: ${txt}`);
    }
    const reader = res.body?.getReader();
    if (!reader) throw new Error("no response body");
    const dec = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += dec.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        const line = block.split("\n").map((l) => l.trim()).find((l) => l.startsWith("data:"));
        if (!line) continue;
        const jsonText = line.replace(/^data:\s*/i, "").trim();
        if (!jsonText) continue;
        let parsed: unknown;
        try {
          parsed = JSON.parse(jsonText);
        } catch {
          continue;
        }
        onEvent(parsed as ExtractStreamEvent);
      }
    }
  },

  // Entities & Graph
  listEntities: (pid: string, entityType?: string) =>
    request<EntityItem[]>(`/projects/${pid}/entities${entityType ? `?entity_type=${entityType}` : ""}`),
  getGraph: (pid: string) => request<GraphData>(`/projects/${pid}/graph`),
  syncGraph: (pid: string) => request<GraphData>(`/projects/${pid}/graph/sync`, { method: "POST" }),
  createGraphNode: (pid: string, d: { label: string; type: string; attrs?: Record<string, unknown> }) =>
    request<GraphNode>(`/projects/${pid}/graph/nodes`, { method: "POST", body: JSON.stringify(d) }),
  deleteGraphNode: (pid: string, nid: string) =>
    request<Record<string, string>>(`/projects/${pid}/graph/nodes/${nid}`, { method: "DELETE" }),
  createGraphEdge: (pid: string, d: { source: string; target: string; type: string; weight?: number }) =>
    request<GraphEdge>(`/projects/${pid}/graph/edges`, { method: "POST", body: JSON.stringify(d) }),
  deleteGraphEdge: (pid: string, eid: string) =>
    request<Record<string, string>>(`/projects/${pid}/graph/edges/${eid}`, { method: "DELETE" }),

  promoteGraphNodeToAgent: (pid: string, nodeId: string, d: { entity_id: string; role_type: string; [k: string]: unknown }) =>
    request<AgentItem>(`/projects/${pid}/graph/nodes/${nodeId}/promote-to-agent`, {
      method: "POST",
      body: JSON.stringify(d),
    }),

  // Timeline
  getTimeline: (pid: string) => request<TimelineEvent[]>(`/projects/${pid}/timeline`),

  // Agents
  initAgents: (pid: string, opts?: { provider?: string; mode?: string; max_agents?: number }) =>
    request<{ agent_count: number; provider: string; roles: string[] }>(`/projects/${pid}/agents/init`, {
      method: "POST", body: JSON.stringify(opts ?? {}),
    }),
  listAgents: (pid: string) => request<AgentItem[]>(`/projects/${pid}/agents`),
  updateAgent: (
    pid: string,
    aid: string,
    body: Partial<{
      role_type: string;
      status: string;
      goals_json: unknown[];
      beliefs_json: unknown[];
      traits_json: unknown[];
      action_space_json: unknown[];
      persona_json: Record<string, unknown>;
      knowledge_scope_json: unknown[];
      relations_json: unknown[];
    }>,
  ) =>
    request<AgentItem>(`/projects/${pid}/agents/${aid}`, { method: "PATCH", body: JSON.stringify(body) }),
  createAgent: (pid: string, d: { entity_id: string; role_type: string; [k: string]: unknown }) =>
    request<AgentItem>(`/projects/${pid}/agents`, { method: "POST", body: JSON.stringify(d) }),
  getAgentDetail: (pid: string, aid: string) => request<AgentDetailResponse>(`/projects/${pid}/agents/${aid}`),
  deleteAgent: (pid: string, aid: string) =>
    request<Record<string, string>>(`/projects/${pid}/agents/${aid}`, { method: "DELETE" }),
  getAgentMemory: (pid: string, aid: string) =>
    request<{ agent_id: string; entity_name: string | null; memory_view: Record<string, unknown>; beliefs_view: Record<string, unknown> }>(`/projects/${pid}/agents/${aid}/memory`),
  getAgentSessions: (pid: string, aid: string) =>
    request<{ agent_id: string; entity_name: string | null; rounds: unknown[] }>(`/projects/${pid}/agents/${aid}/sessions`),

  // Simulations
  listSimulations: (pid: string, limit: number = 50) =>
    request<SimulationRun[]>(`/projects/${pid}/simulations?limit=${limit}`),
  updateSimulation: (pid: string, rid: string, d: { run_name?: string }) =>
    request<SimulationRun>(`/projects/${pid}/simulations/${rid}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteSimulation: (pid: string, rid: string) =>
    request<{ run_id: string; status: string }>(`/projects/${pid}/simulations/${rid}`, { method: "DELETE" }),
  createSimulation: (
    pid: string,
    d: { run_name?: string; max_rounds?: number; scenario_id?: string; provider?: string; mode?: LLMMode },
  ) =>
    request<{
      run_id: string;
      status: string;
      current_round: number;
      total_events: number;
      provider?: string | null;
      mode?: string | null;
      elapsed_ms?: number | null;
    }>(`/projects/${pid}/simulations`, { method: "POST", body: JSON.stringify(d) }),
  getSimulation: (pid: string, rid: string) => request<SimulationDetailResponse>(`/projects/${pid}/simulations/${rid}`),
  getRunTrust: (pid: string, rid: string) =>
    request<TrustSnapshot>(`/projects/${pid}/simulations/${rid}/trust`),
  listSimulationRounds: (pid: string, rid: string) =>
    request<{ rounds: unknown[] }>(`/projects/${pid}/simulations/${rid}/rounds`),
  getSimulationRound: (pid: string, rid: string, round: number) =>
    request<unknown>(`/projects/${pid}/simulations/${rid}/rounds/${round}`),
  getAgentInteractions: (pid: string, rid: string) =>
    request<{ run_id: string; interaction_matrix: unknown[]; influence_edges: unknown[]; agent_compare: unknown[] }>(
      `/projects/${pid}/simulations/${rid}/agent-interactions`),
  getSimulationGraph: (pid: string, rid: string) => request<GraphData>(`/projects/${pid}/simulations/${rid}/graph`),
  getSimulationRoundGraph: (pid: string, rid: string, roundNo: number) =>
    request<GraphData>(`/projects/${pid}/simulations/${rid}/graph/rounds/${roundNo}`),

  /**
   * 仿真 SSE 流。传入 AbortSignal 以支持页面卸载 / 项目切换时主动取消请求。
   * 调用侧应为每次调用新建 AbortController，并在效果 Hook cleanup 里 abort()。
   */
  streamSimulation: (
    pid: string,
    d: { run_name?: string; max_rounds?: number; provider?: string; mode?: LLMMode },
    signal: AbortSignal,
  ) => streamSimulationSSE(pid, d, signal),

  // Interventions & Branches
  createIntervention: (pid: string, d: { run_id: string; target_round_no?: number; intervention_type: string; title: string; raw_input: string }) =>
    request<{ intervention_id: string; status: string }>(`/projects/${pid}/interventions`, {
      method: "POST", body: JSON.stringify(d) }),
  listInterventions: (pid: string) => request<InterventionItem[]>(`/projects/${pid}/interventions`),
  applyIntervention: (pid: string, iid: string, d: { new_run_name?: string; max_rounds?: number }) =>
    request<{ branch_id: string; run_id: string; status: string }>(
      `/projects/${pid}/interventions/${iid}/apply`, { method: "POST", body: JSON.stringify(d) }),
  listBranches: (pid: string, runId?: string) =>
    request<BranchItem[]>(`/projects/${pid}/branches${runId ? `?run_id=${runId}` : ""}`),

  // Reports
  createReport: (pid: string, d: { run_id?: string; scenario_id?: string; report_type?: "simple" | "detailed"; title?: string; mode?: LLMMode }) =>
    request<{ report_id: string; status: string }>(`/projects/${pid}/reports`, {
      method: "POST", body: JSON.stringify(d) }),
  listReports: async (pid: string) => {
    const items = await request<unknown[]>(`/projects/${pid}/reports`);
    return items.map((item) => normalizeReportItem(item));
  },
  getReport: async (pid: string, rid: string) => {
    const item = await request<unknown>(`/projects/${pid}/reports/${rid}`);
    return normalizeReportItem(item);
  },

  downloadReport: async (pid: string, rid: string, format: string = "md") => {
    const res = await fetch(
      `${API_BASE}/projects/${pid}/reports/${rid}/download?format=${encodeURIComponent(format)}`,
      { method: "GET", headers: authHeaders() },
    );
    if (!res.ok) {
      const txt = await res.text().catch(() => "unknown");
      throw new Error(`Download ${res.status}: ${txt}`);
    }
    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/pdf") || format === "pdf") {
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `report-${rid}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1500);
      return;
    }

    let downloadText = "";
    if (contentType.includes("application/json")) {
      const j = await res.json().catch(() => null);
      // 后端可能直接返回字符串，也可能是 {content: "..."} / {data: "..."} 等
      if (typeof j === "string") downloadText = j;
      else if (isRecord(j)) {
        downloadText =
          pickFirstStringField(j, ["content", "data", "content_md", "markdown_content"]) ||
          JSON.stringify(j, null, 2);
      } else {
        downloadText = String(j);
      }
    } else {
      downloadText = await res.text();
    }

    const blob = new Blob([downloadText], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `report-${rid}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  },

  chatReport: (pid: string, rid: string, d: { message: string; mode?: string | null }) =>
    request<ReportChatResponse>(`/projects/${pid}/reports/${rid}/chat`, {
      method: "POST",
      body: JSON.stringify(d),
    }),

  /**
   * 报告问答 SSE：逐 token（或字）推送，最后一条 type=done。
   * 可选 signal：传入后可在组件卸载 / 用户主动取消时 abort 请求，避免后台流残留。
   */
  chatReportStream: async (
    pid: string,
    rid: string,
    d: { message: string; mode?: string | null },
    onEvent: (e: ReportChatStreamEvent) => void,
    signal?: AbortSignal,
  ): Promise<void> => {
    const res = await fetch(`${API_BASE}/projects/${pid}/reports/${rid}/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream", ...authHeaders() },
      body: JSON.stringify(d),
      signal,
    });
    if (!res.ok) {
      const txt = await res.text().catch(() => "unknown");
      onEvent({ type: "error", message: `HTTP ${res.status}: ${txt}` });
      return;
    }
    const reader = res.body?.getReader();
    if (!reader) {
      onEvent({ type: "error", message: "no response body" });
      return;
    }
    const dec = new TextDecoder();
    let buffer = "";
    for (;;) {
      if (signal?.aborted) { reader.cancel().catch(() => {}); break; }
      const { done, value } = await reader.read();
      if (done) break;
      buffer += dec.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        const line = block.split("\n").map((l) => l.trim()).find((l) => l.startsWith("data:"));
        if (!line) continue;
        const jsonText = line.replace(/^data:\s*/i, "").trim();
        if (!jsonText) continue;
        let parsed: unknown;
        try {
          parsed = JSON.parse(jsonText);
        } catch {
          continue;
        }
        const o = parsed as Record<string, unknown>;
        const t = o.type;
        if (t === "token" && typeof o.text === "string") onEvent({ type: "token", text: o.text });
        else if (t === "done") {
          const cits = Array.isArray(o.citations) ? (o.citations as Array<Record<string, unknown>>) : [];
          const sm = typeof o.source_method === "string" ? o.source_method : "";
          onEvent({ type: "done", citations: cits, source_method: sm });
        } else if (t === "error" && typeof o.message === "string") onEvent({ type: "error", message: o.message });
      }
    }
  },

  // LLM
  listProviders: () => request<LLMProviderItem[]>("/llm/providers"),
  createProvider: (d: {
    provider_code: string;
    display_name: string;
    provider_kind: string;
    transport_kind?: string;
    endpoint_type?: string;
    base_url?: string;
    api_key?: string;
    enabled?: boolean;
  }) =>
    request<LLMProviderItem>("/llm/providers", { method: "POST", body: JSON.stringify(d) }),
  updateProvider: (id: string, d: Partial<LLMProviderItem & { api_key: string }>) =>
    request<LLMProviderItem>(`/llm/providers/${id}`, { method: "PATCH", body: JSON.stringify(d) }),
  discoverProviderModels: (
    id: string,
    d?: Partial<{
      import_all: boolean;
      overwrite_existing: boolean;
      mark_new_enabled: boolean;
      max_items: number;
    }>,
  ) =>
    request<LLMProviderModelDiscoverResult>(`/llm/providers/${id}/discover-models`, {
      method: "POST",
      body: JSON.stringify(
        d ?? {
          import_all: true,
          overwrite_existing: false,
          mark_new_enabled: true,
          max_items: 200,
        },
      ),
    }),
  syncProviderModels: (id: string) =>
    request<{ updated: number }>(`/llm/providers/${id}/sync-models`, { method: "POST" }),
  deleteProvider: (id: string) => request<Record<string, string>>(`/llm/providers/${id}`, { method: "DELETE" }),

  listModelCatalog: (providerId?: string) =>
    request<LLMModelCatalogItem[]>(`/llm/model-catalog${providerId ? `?provider_id=${providerId}` : ""}`),

  listModels: () => request<LLMModelItem[]>("/llm/models"),
  createModel: (d: {
    model_code: string;
    display_name: string;
    provider_id?: string;
    base_url?: string | null;
    api_key?: string | null;
    model_family?: string;
    context_window?: number;
    upstream_model_id?: string;
    tags_json?: unknown[];
    enabled?: boolean;
  }) =>
    request<LLMModelItem>("/llm/models", { method: "POST", body: JSON.stringify(d) }),
  updateModel: (id: string, d: Partial<LLMModelItem> & { api_key?: string | null }) =>
    request<LLMModelItem>(`/llm/models/${id}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteModel: (id: string) => request<Record<string, string>>(`/llm/models/${id}`, { method: "DELETE" }),
  testModelConnectivity: (id: string) =>
    request<LLMModelConnectivityResult>(`/llm/models/${id}/connectivity-test`, { method: "POST" }),

  listRoutingPolicies: () => request<LLMRoutingPolicyItem[]>("/llm/routing-policies"),
  createRoutingPolicy: (d: {
    policy_code: string;
    name: string;
    task_type: string;
    mode?: string;
    provider_id?: string | null;
    model_id?: string | null;
    priority?: number;
    project_id?: string | null;
    action_type?: string;
    config_json?: Record<string, unknown>;
    enabled?: boolean;
  }) =>
    request<LLMRoutingPolicyItem>("/llm/routing-policies", { method: "POST", body: JSON.stringify(d) }),

  updateRoutingPolicy: (id: string, d: Partial<LLMRoutingPolicyItem>) =>
    request<LLMRoutingPolicyItem>(`/llm/routing-policies/${id}`, {
      method: "PATCH",
      body: JSON.stringify(d),
    }),
  deleteRoutingPolicy: (id: string) => request<Record<string, string>>(`/llm/routing-policies/${id}`, { method: "DELETE" }),

  listRoutingCandidates: (policyId?: string) =>
    request<LLMRoutingCandidateItem[]>(`/llm/routing-candidates${policyId ? `?policy_id=${policyId}` : ""}`),
  createRoutingCandidate: (d: {
    policy_id: string;
    order_no: number;
    provider_id?: string | null;
    model_id?: string | null;
    enabled?: boolean;
    config_json?: Record<string, unknown>;
  }) =>
    request<LLMRoutingCandidateItem>("/llm/routing-candidates", { method: "POST", body: JSON.stringify(d) }),
  updateRoutingCandidate: (id: string, d: Partial<LLMRoutingCandidateItem>) =>
    request<LLMRoutingCandidateItem>(`/llm/routing-candidates/${id}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteRoutingCandidate: (id: string) =>
    request<Record<string, string>>(`/llm/routing-candidates/${id}`, { method: "DELETE" }),

  resolveRoute: (d: { task_type: string; mode?: string; project_id?: string | null }) =>
    request<LLMResolveResponse>(
      `/llm/resolve?task_type=${encodeURIComponent(d.task_type)}&mode=${encodeURIComponent(d.mode || "balanced")}${d.project_id ? `&project_id=${encodeURIComponent(d.project_id)}` : ""}`,
    ),
  resolveRoutePreview: (d: {
    task_type: string;
    mode?: string;
    project_id?: string | null;
    include_disabled_policies?: boolean;
  }) =>
    request<LLMResolvePreviewResponse>("/llm/resolve-preview", { method: "POST", body: JSON.stringify(d) }),

  // Observability
  listLLMCalls: (limit = 100) => request<LLMCallTraceItem[]>(`/observability/llm-calls?limit=${limit}`),
  getLLMCall: (id: string) => request<LLMCallTraceItem>(`/observability/llm-calls/${id}`),
  getSimulationMetrics: (rid: string) => request<Record<string, unknown>>(`/observability/simulations/${rid}/metrics`),
  listScenarioErrors: (limit = 100) => request<unknown[]>(`/observability/scenario-errors?limit=${limit}`),

  // Scenarios
  listScenarios: () => request<ScenarioItem[]>("/scenarios"),
  createScenario: (d: {
    scenario_type: string;
    display_name: string;
    description?: string | null;
    enabled?: boolean;
    config_json?: Record<string, unknown>;
  }) => request<ScenarioItem>("/scenarios", { method: "POST", body: JSON.stringify(d) }),
  getScenario: (id: string) => request<ScenarioItem>(`/scenarios/${id}`),
  updateScenario: (
    id: string,
    d: {
      display_name?: string;
      description?: string | null;
      enabled?: boolean | null;
      config_json?: Record<string, unknown> | null;
    },
  ) => request<ScenarioItem>(`/scenarios/${id}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteScenario: (id: string) => request<Record<string, string>>(`/scenarios/${id}`, { method: "DELETE" }),
  validateScenario: (id: string) =>
    request<{
      valid: boolean;
      scenario_id: string | null;
      scenario_type: string;
      version_no: number | null;
      field_errors: { field?: string; message?: string }[];
    }>(`/scenarios/${id}/validate`),
  publishScenario: (id: string) =>
    request<{
      scenario_id: string;
      scenario_type: string;
      version_no: number;
      published_at: string | null;
    }>(`/scenarios/${id}/publish`, { method: "POST" }),
  listScenarioRoles: (id: string) => request<ScenarioRoleTemplateItem[]>(`/scenarios/${id}/roles`),
  createScenarioRole: (
    id: string,
    d: {
      role_type: string;
      display_name: string;
      entity_match_rules?: Record<string, unknown>;
      config_json?: Record<string, unknown>;
    },
  ) => request<ScenarioRoleTemplateItem>(`/scenarios/${id}/roles`, { method: "POST", body: JSON.stringify(d) }),
  updateScenarioRole: (
    id: string,
    roleId: string,
    d: {
      display_name?: string;
      entity_match_rules?: Record<string, unknown>;
      config_json?: Record<string, unknown>;
    },
  ) => request<ScenarioRoleTemplateItem>(`/scenarios/${id}/roles/${roleId}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteScenarioRole: (id: string, roleId: string) =>
    request<Record<string, string>>(`/scenarios/${id}/roles/${roleId}`, { method: "DELETE" }),

  listScenarioRules: (id: string) => request<ScenarioRuleConfigItem[]>(`/scenarios/${id}/rules`),
  createScenarioRule: (id: string, d: { config_json?: Record<string, unknown> }) =>
    request<ScenarioRuleConfigItem>(`/scenarios/${id}/rules`, { method: "POST", body: JSON.stringify(d) }),
  updateScenarioRule: (id: string, ruleId: string, d: { config_json?: Record<string, unknown> }) =>
    request<ScenarioRuleConfigItem>(`/scenarios/${id}/rules/${ruleId}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteScenarioRule: (id: string, ruleId: string) =>
    request<Record<string, string>>(`/scenarios/${id}/rules/${ruleId}`, { method: "DELETE" }),

  listScenarioInteractions: (id: string) => request<ScenarioInteractionTemplateItem[]>(`/scenarios/${id}/interactions`),
  createScenarioInteraction: (
    id: string,
    d: {
      template_code: string;
      display_name: string;
      config_json?: Record<string, unknown>;
    },
  ) => request<ScenarioInteractionTemplateItem>(`/scenarios/${id}/interactions`, { method: "POST", body: JSON.stringify(d) }),
  updateScenarioInteraction: (
    id: string,
    templateId: string,
    d: {
      display_name?: string;
      config_json?: Record<string, unknown>;
    },
  ) => request<ScenarioInteractionTemplateItem>(`/scenarios/${id}/interactions/${templateId}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteScenarioInteraction: (id: string, templateId: string) =>
    request<Record<string, string>>(`/scenarios/${id}/interactions/${templateId}`, { method: "DELETE" }),

  listScenarioGraphPolicies: (id: string) => request<ScenarioGraphPolicyItem[]>(`/scenarios/${id}/graph-policies`),
  createScenarioGraphPolicy: (
    id: string,
    d: {
      policy_code: string;
      display_name: string;
      config_json?: Record<string, unknown>;
    },
  ) => request<ScenarioGraphPolicyItem>(`/scenarios/${id}/graph-policies`, { method: "POST", body: JSON.stringify(d) }),
  updateScenarioGraphPolicy: (
    id: string,
    policyId: string,
    d: {
      display_name?: string;
      config_json?: Record<string, unknown>;
    },
  ) => request<ScenarioGraphPolicyItem>(`/scenarios/${id}/graph-policies/${policyId}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteScenarioGraphPolicy: (id: string, policyId: string) =>
    request<Record<string, string>>(`/scenarios/${id}/graph-policies/${policyId}`, { method: "DELETE" }),

  listScenarioReportTemplates: (id: string) => request<ScenarioReportTemplateItem[]>(`/scenarios/${id}/report-templates`),
  createScenarioReportTemplate: (
    id: string,
    d: {
      template_code: string;
      display_name: string;
      config_json?: Record<string, unknown>;
    },
  ) => request<ScenarioReportTemplateItem>(`/scenarios/${id}/report-templates`, { method: "POST", body: JSON.stringify(d) }),
  updateScenarioReportTemplate: (
    id: string,
    templateId: string,
    d: {
      display_name?: string;
      config_json?: Record<string, unknown>;
    },
  ) => request<ScenarioReportTemplateItem>(`/scenarios/${id}/report-templates/${templateId}`, { method: "PATCH", body: JSON.stringify(d) }),
  deleteScenarioReportTemplate: (id: string, templateId: string) =>
    request<Record<string, string>>(`/scenarios/${id}/report-templates/${templateId}`, { method: "DELETE" }),

  // Jobs
  getJob: (id: string) => request<JobItem>(`/jobs/${id}`),
};

function normalizeReportItem(value: unknown): ReportItem {
  const item = isRecord(value) ? value : {};
  const reportJson = isRecord(item.report_json)
    ? item.report_json
    : isRecord(item.content_json)
      ? item.content_json
      : {};
  const markdownContent =
    (typeof item.markdown_content === "string" && item.markdown_content) ||
    (typeof item.content_md === "string" && item.content_md) ||
    null;
  const metaJson = isRecord(item.meta_json) ? item.meta_json : {};

  return {
    id: String(item.id ?? ""),
    project_id: String(item.project_id ?? ""),
    run_id: item.run_id ? String(item.run_id) : undefined,
    scenario_id: item.scenario_id ? String(item.scenario_id) : undefined,
    report_type: item.report_type === "detailed" ? "detailed" : "simple",
    title: String(item.title ?? ""),
    status: String(item.status ?? ""),
    report_json: reportJson,
    markdown_content: markdownContent,
    content_md: markdownContent,
    content_json: reportJson,
    meta_json: metaJson,
    created_at: String(item.created_at ?? ""),
    updated_at: String(item.updated_at ?? item.created_at ?? ""),
  };
}
