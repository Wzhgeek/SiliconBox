/**
 * API 客户端 — 统一封装后端接口调用
 */
import axios from 'axios'

const http = axios.create({
  baseURL: '/api/v1',
  timeout: 30000,
})

http.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const msg = err.response?.data?.detail || err.message || 'unknown error'
    return Promise.reject(new Error(msg))
  },
)

/* ========== 类型定义 ========== */

export interface Project {
  id: string
  code: string
  name: string
  scenario_type: string
  status: string
  description: string | null
  demo_dataset_code: string | null
  created_at: string
  updated_at: string
}

export interface ProjectDetail extends Project {
  document_count: number
  job_count: number
  entity_count?: number
  relationship_count?: number
  agent_count?: number
  simulation_run_count?: number
  branch_count?: number
  intervention_count?: number
  latest_run_summary?: Record<string, unknown> | null
  latest_report_summary?: Record<string, unknown> | null
}

export interface DocumentItem {
  id: string
  project_id: string
  name: string
  source_type: string
  file_type: string
  parse_status: string
  content_text: string | null
  created_at: string
}

export interface EntityItem {
  id: string
  entity_code: string
  entity_type: string
  name: string
  summary: string | null
  attrs_json: Record<string, unknown>
  confidence_score: number | null
}

export interface GraphNode {
  id: string
  label: string
  type: string
  attrs: Record<string, unknown>
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  type: string
  weight: number | null
  attrs?: Record<string, unknown>
}

export interface GraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
  stats: { node_count: number; edge_count: number }
  metadata?: Record<string, unknown>
}

export interface TimelineEvent {
  id: string
  event_code: string
  event_type: string
  title: string
  description: string | null
  happened_at_label: string | null
  round_no: number | null
  importance_score: number | null
  related_entity_ids: string[]
  payload_json?: Record<string, unknown>
}

export interface AgentItem {
  id: string
  entity_id: string
  role_type: string
  status: string
  goals_json: string[]
  beliefs_json: string[]
  traits_json: string[]
  knowledge_scope_json?: string[]
  relations_json?: string[]
  action_space_json?: string[]
  persona_json: Record<string, unknown>
  init_source?: string
}

export interface AgentTrajectoryPoint {
  round_no: number
  selected_action: string | null
  last_actions: string[]
  pressure_level: number | null
  knowledge_score: number | null
  visible_event_titles: string[]
  belief_hints: string[]
}

export interface AgentDetail {
  agent: AgentItem
  entity_name: string | null
  latest_state: Record<string, unknown>
  memory_view: Record<string, unknown>
  beliefs_view: Record<string, unknown>
  trajectory: AgentTrajectoryPoint[]
}

export interface AgentSessionRound {
  round_no: number
  session_key: string | null
  observation_summary: Record<string, unknown>
  belief_updates: Record<string, unknown>
  candidate_actions: Record<string, unknown>[]
  final_decision: Record<string, unknown>
  reflection_notes: string[]
  llm_raw_plan: Record<string, unknown>
  llm_raw_reflection: Record<string, unknown>
}

export interface AgentInteractions {
  run_id: string
  interaction_matrix: Record<string, unknown>[]
  influence_edges: Record<string, unknown>[]
  agent_compare: Record<string, unknown>[]
}

export interface ReportItem {
  id: string
  project_id: string
  run_id: string
  branch_id: string | null
  report_type: string
  title: string
  status: string
  report_json: Record<string, unknown>
  markdown_content: string | null
  created_at: string
}

export interface ProjectDashboard {
  project: Project
  counts: Record<string, number>
  graph_stats: Record<string, number>
  latest_run: Record<string, unknown> | null
  latest_round_summary: Record<string, unknown> | null
  latest_report_summary: Record<string, unknown> | null
  scenario_template: Record<string, unknown> | null
}

export interface SimulationRun {
  id: string
  run_name: string
  status: string
  current_round: number
  max_rounds: number
  scenario_type: string
  config_json: Record<string, unknown>
  summary_json: Record<string, unknown>
  created_at: string
}

export interface WorldState {
  id: string
  round_no: number
  snapshot_json: Record<string, unknown>
}

export interface SimulationRound {
  round_no: number
  state: WorldState | null
  events: TimelineEvent[]
}

export interface SSEEvent {
  type: string
  [key: string]: unknown
}

export interface BranchItem {
  id: string
  branch_name: string
  trigger_type: string
  trigger_round_no: number
  trigger_reason: string | null
  probability_score: number | null
  risk_score: number | null
  branch_status: string
  branch_summary: Record<string, unknown>
}

export interface InterventionItem {
  id: string
  intervention_type: string
  title: string
  raw_input: string
  status: string
  target_round_no: number | null
}

/* ========== API 方法 ========== */

function getData<T>(res: unknown): T {
  return (res as { data: T }).data
}

export const api = {
  // 项目
  listProjects: (status?: string) =>
    http.get('/projects', { params: status ? { status } : {} }).then((r) => getData<Project[]>(r)),
  getProject: (id: string) => http.get(`/projects/${id}`).then((r) => getData<ProjectDetail>(r)),
  createProject: (data: { name: string; scenario_type: string; description?: string; demo_dataset_code?: string }) =>
    http.post('/projects', data).then((r) => getData<Project>(r)),
  deleteProject: (id: string) => http.delete(`/projects/${id}`).then((r) => getData<Project>(r)),
  restoreProject: (id: string) => http.post(`/projects/${id}/restore`).then((r) => getData<Project>(r)),
  permanentDeleteProject: (id: string) => http.delete(`/projects/${id}/permanent`).then((r) => getData<{ deleted: boolean }>(r)),

  // 文档
  listDocuments: (projectId: string) =>
    http.get(`/projects/${projectId}/documents`).then((r) => getData<DocumentItem[]>(r)),
  importDemo: (projectId: string, code: string) =>
    http
      .post(`/projects/${projectId}/documents/import-demo`, { demo_dataset_code: code })
      .then((r) => getData<{ document_id: string; parse_status: string }>(r)),

  // 抽取
  extract: (projectId: string, provider?: string) =>
    http
      .post(`/projects/${projectId}/extract`, { provider })
      .then(
        (r) =>
          getData<{
            job_id: string
            entity_count: number
            relationship_count: number
            timeline_event_count: number
          }>(r),
      ),

  // 图谱
  getGraph: (projectId: string) => http.get(`/projects/${projectId}/graph`).then((r) => getData<GraphData>(r)),
  listEntities: (projectId: string) =>
    http.get(`/projects/${projectId}/entities`).then((r) => getData<EntityItem[]>(r)),
  getTimeline: (projectId: string) =>
    http.get(`/projects/${projectId}/timeline`).then((r) => getData<TimelineEvent[]>(r)),

  // Agent
  initAgents: (projectId: string) =>
    http
      .post(`/projects/${projectId}/agents/init`, {})
      .then((r) => getData<{ agent_count: number; roles: string[] }>(r)),
  listAgents: (projectId: string) => http.get(`/projects/${projectId}/agents`).then((r) => getData<AgentItem[]>(r)),
  getAgentDetail: (projectId: string, agentId: string) =>
    http.get(`/projects/${projectId}/agents/${agentId}`).then((r) => getData<AgentDetail>(r)),
  getAgentMemory: (projectId: string, agentId: string) =>
    http.get(`/projects/${projectId}/agents/${agentId}/memory`).then((r) => getData<Record<string, unknown>>(r)),
  getAgentSessions: (projectId: string, agentId: string) =>
    http
      .get(`/projects/${projectId}/agents/${agentId}/sessions`)
      .then((r) => getData<{ agent_id: string; entity_name: string | null; rounds: AgentSessionRound[] }>(r)),
  getAgentInteractions: (projectId: string, runId: string) =>
    http
      .get(`/projects/${projectId}/simulations/${runId}/interactions`)
      .then((r) => getData<AgentInteractions>(r)),

  // 模拟
  createSimulation: (projectId: string, data: { run_name?: string; max_rounds?: number }) =>
    http.post(`/projects/${projectId}/simulations`, data).then(
      (r) =>
        getData<{ run_id: string; status: string; current_round: number; total_events: number }>(r),
    ),
  getSimulation: (projectId: string, runId: string) =>
    http
      .get(`/projects/${projectId}/simulations/${runId}`)
      .then((r) => getData<{ run: SimulationRun; states: WorldState[]; events: TimelineEvent[] }>(r)),

  // 轮次查询
  listRounds: (projectId: string, runId: string) =>
    http
      .get(`/projects/${projectId}/simulations/${runId}/rounds`)
      .then((r) => getData<{ run: SimulationRun; rounds: SimulationRound[] }>(r)),
  getRound: (projectId: string, runId: string, roundNo: number) =>
    http
      .get(`/projects/${projectId}/simulations/${runId}/rounds/${roundNo}`)
      .then((r) => getData<{ run: SimulationRun; round: SimulationRound }>(r)),

  // 推演图谱
  getSimulationGraph: (projectId: string, runId: string) =>
    http.get(`/projects/${projectId}/simulations/${runId}/graph`).then((r) => getData<GraphData>(r)),
  getSimulationRoundGraph: (projectId: string, runId: string, roundNo: number) =>
    http
      .get(`/projects/${projectId}/simulations/${runId}/graph/rounds/${roundNo}`)
      .then((r) => getData<GraphData>(r)),

  // 流式推演 (SSE) — 使用 fetch 直接处理，避免 axios 超时限制
  streamSimulation: (
    projectId: string,
    data: { run_name?: string; max_rounds?: number },
    onEvent: (event: SSEEvent) => void,
    onDone: () => void,
    onError: (err: Error) => void,
  ): (() => void) => {
    const controller = new AbortController()
    fetch(`http://127.0.0.1:8000/api/v1/projects/${projectId}/simulations/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
      signal: controller.signal,
    })
      .then(async (res) => {
        if (!res.ok) throw new Error(`SSE ${res.status}`)
        const reader = res.body?.getReader()
        if (!reader) throw new Error('无法读取流')
        const decoder = new TextDecoder()
        let buffer = ''
        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split('\n')
          buffer = lines.pop() || ''
          let eventType = 'message'
          for (const line of lines) {
            if (line.startsWith('event: ')) {
              eventType = line.slice(7).trim()
            } else if (line.startsWith('data: ')) {
              try {
                const parsed = JSON.parse(line.slice(6))
                onEvent({ ...parsed, type: eventType })
              } catch {
                /* 忽略解析错误 */
              }
              eventType = 'message'
            }
          }
        }
        onDone()
      })
      .catch((err) => {
        if (err.name !== 'AbortError') onError(err)
      })
    return () => controller.abort()
  },

  // 干预与分支出
  createIntervention: (
    projectId: string,
    data: {
      run_id: string
      target_round_no?: number
      intervention_type: string
      title: string
      raw_input: string
    },
  ) =>
    http
      .post(`/projects/${projectId}/interventions`, data)
      .then((r) => getData<{ intervention_id: string; status: string }>(r)),
  applyIntervention: (
    projectId: string,
    interventionId: string,
    data: { new_run_name?: string; max_rounds?: number },
  ) =>
    http
      .post(`/projects/${projectId}/interventions/${interventionId}/apply`, data)
      .then((r) => getData<{ branch_id: string; run_id: string; status: string }>(r)),
  listInterventions: (projectId: string) =>
    http.get(`/projects/${projectId}/interventions`).then((r) => getData<InterventionItem[]>(r)),
  listBranches: (projectId: string, runId?: string) =>
    http
      .get(`/projects/${projectId}/branches${runId ? `?run_id=${runId}` : ''}`)
      .then((r) => getData<BranchItem[]>(r)),

  // 仪表盘
  getDashboard: (projectId: string) =>
    http.get(`/projects/${projectId}/dashboard`).then((r) => getData<ProjectDashboard>(r)),

  // 报告
  createReport: (projectId: string, data: { run_id: string; branch_id?: string; report_type?: string; title?: string }) =>
    http
      .post(`/projects/${projectId}/reports`, data)
      .then((r) => getData<{ report_id: string; status: string }>(r)),
  listReports: (projectId: string) => http.get(`/projects/${projectId}/reports`).then((r) => getData<ReportItem[]>(r)),
  getReport: (projectId: string, reportId: string) =>
    http.get(`/projects/${projectId}/reports/${reportId}`).then((r) => getData<ReportItem>(r)),
  chatReport: (projectId: string, reportId: string, message: string) =>
    http
      .post(`/projects/${projectId}/reports/${reportId}/chat`, { message })
      .then(
        (r) => getData<{ answer: string; citations: Record<string, unknown>[]; source_method: string }>(r),
      ),

  // 图谱编辑
  syncGraph: (projectId: string) =>
    http.post(`/projects/${projectId}/graph/sync`).then((r) => getData<GraphData>(r)),
  createGraphNode: (projectId: string, data: { label: string; type: string; attrs?: Record<string, unknown> }) =>
    http.post(`/projects/${projectId}/graph/nodes`, data).then((r) => getData<GraphNode>(r)),
  deleteGraphNode: (projectId: string, nodeId: string) =>
    http.delete(`/projects/${projectId}/graph/nodes/${nodeId}`),
  createGraphEdge: (
    projectId: string,
    data: { source: string; target: string; type: string; weight?: number },
  ) => http.post(`/projects/${projectId}/graph/edges`, data).then((r) => getData<GraphEdge>(r)),
  deleteGraphEdge: (projectId: string, edgeId: string) =>
    http.delete(`/projects/${projectId}/graph/edges/${edgeId}`),
  promoteNodeToAgent: (
    projectId: string,
    nodeId: string,
    data: { entity_id: string; role_type: string },
  ) =>
    http
      .post(`/projects/${projectId}/graph/nodes/${nodeId}/promote-agent`, data)
      .then((r) => getData<AgentItem>(r)),
}
