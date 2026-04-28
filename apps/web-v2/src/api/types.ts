/**
 * Silicon Sandbox 业务类型定义。
 *
 * 来源：apps/api/app/schemas/*.py + api_doc/openapi.json + frontend-migration-logic-notes.md
 *
 * 设计原则：
 *   - 严格按 backend schema 字段命名（snake_case）
 *   - JSON 字段（goals_json/persona_json 等）使用 Record<string, unknown>，业务里用类型断言收窄
 *   - 所有 ID 用 string（UUID 序列化）
 *   - 时间用 string（ISO 8601）
 *   - 枚举字段用 type union
 *
 * 注意：notes 第 11.10.1 节指出当前 silicon-sandbox-ui 类型偏窄；本文件以 backend
 *       schema 为准，对偏窄字段补全。
 */

/* ============================================================
 * 通用
 * ============================================================ */

export type ID = string;

/** LLM 任务模式 — 必须贯穿抽取/Agent/仿真/报告/问答 */
export type LlmMode = "fast" | "balanced" | "deep";

export interface ServiceHealth {
  name: string;
  status: "ok" | "degraded" | "down";
  detail?: string;
}

export interface HealthResponse {
  status: "ok" | "degraded" | "down";
  services?: ServiceHealth[];
}

export interface JobItem {
  id: ID;
  project_id?: ID | null;
  job_type: string;
  status: "pending" | "running" | "success" | "failed";
  progress?: number | null;
  request_json?: Record<string, unknown> | null;
  result_json?: Record<string, unknown> | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

/* ============================================================
 * Project
 * ============================================================ */

export type ScenarioType = string; // 后端动态校验，不再硬编码 "case_reasoning" | "social_opinion"

export interface ProjectItem {
  id: ID;
  code: string;
  name: string;
  description?: string | null;
  scenario_type: ScenarioType;
  status: string;
  created_at: string;
  updated_at: string;
}

/** 项目详情（GET /projects/{id}），补全 notes 11.10.1 偏窄字段 */
export interface ProjectDetail extends ProjectItem {
  document_count: number;
  job_count: number;
  entity_count?: number;
  relationship_count?: number;
  agent_count?: number;
  simulation_run_count?: number;
  branch_count?: number;
  intervention_count?: number;
  latest_run_summary?: Record<string, unknown> | null;
  latest_report_summary?: Record<string, unknown> | null;
}

export interface ProjectCreateRequest {
  name: string;
  scenario_type: ScenarioType;
  description?: string;
}

export interface ProjectUpdateRequest {
  name?: string;
  description?: string;
  status?: string;
}

/** GET /projects/{id}/dashboard - 强类型聚合 */
export interface ProjectDashboard {
  project: ProjectItem;
  counts: Record<string, number>;
  graph_stats?: Record<string, unknown> | null;
  latest_run?: Record<string, unknown> | null;
  latest_round_summary?: Record<string, unknown> | null;
  latest_report_summary?: Record<string, unknown> | null;
  scenario_template?: Record<string, unknown> | null;
  scenario_meta?: Record<string, unknown> | null;
}

/* ============================================================
 * Document
 * ============================================================ */

export type FileType = "pdf" | "docx" | "txt" | "md" | "json" | "csv" | string;

export interface DocumentItem {
  id: ID;
  project_id: ID;
  name: string;
  source_type: string;
  file_type: FileType;
  storage_path?: string | null;
  content_text?: string | null;
  parse_status: "pending" | "success" | "failed" | string;
  parse_error?: string | null;
  meta_json?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentCreateResponse {
  document_id: ID;
  parse_status: string;
}

/* ============================================================
 * Extraction (Entities / Relationships / Timeline)
 * ============================================================ */

export interface EntityItem {
  id: ID;
  project_id: ID;
  entity_type: string;
  name: string;
  attributes_json?: Record<string, unknown> | null;
  source_doc_id?: ID | null;
  created_at: string;
}

export interface RelationshipItem {
  id: ID;
  project_id: ID;
  source_entity_id: ID;
  target_entity_id: ID;
  relation_type: string;
  attributes_json?: Record<string, unknown> | null;
  source_doc_id?: ID | null;
  created_at: string;
}

export interface TimelineEventItem {
  id: ID;
  project_id: ID;
  run_id?: ID | null;
  round_no?: number | null;
  occurred_at?: string | null;
  event_type: string;
  title?: string | null;
  description?: string | null;
  meta_json?: Record<string, unknown> | null;
  attributes_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface ExtractRequest {
  /** 可选指定文档子集，省略则用项目所有文档 */
  document_ids?: ID[];
  /** LLM 模式 */
  mode?: LlmMode;
  provider?: string;
  max_entities?: number;
  max_relationships?: number;
  max_timeline_events?: number;
}

export interface ExtractResponse {
  status: string;
  provider?: string;
  entity_count: number;
  relationship_count: number;
  timeline_count: number;
  job_id?: ID | null;
  message?: string;
}

/* ============================================================
 * Graph
 * ============================================================ */

export interface GraphNode {
  id: string;
  label: string;
  type?: string;
  /** 业务字段（实体类型/角色等），随后端 schema 扩展 */
  properties?: Record<string, unknown> | null;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  type?: string;
  properties?: Record<string, unknown> | null;
}

export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  meta?: Record<string, unknown> | null;
}

export interface GraphNodeCreateRequest {
  id?: string;
  label: string;
  type?: string;
  properties?: Record<string, unknown>;
}

export interface GraphNodeUpdateRequest {
  label?: string;
  type?: string;
  properties?: Record<string, unknown>;
}

export interface GraphEdgeCreateRequest {
  id?: string;
  source: string;
  target: string;
  label?: string;
  type?: string;
  properties?: Record<string, unknown>;
}

export interface GraphEdgeUpdateRequest {
  label?: string;
  type?: string;
  properties?: Record<string, unknown>;
}

export interface GraphDiffResponse {
  added_nodes: GraphNode[];
  removed_nodes: GraphNode[];
  added_edges: GraphEdge[];
  removed_edges: GraphEdge[];
  /** 后端可能返回更多字段；前端透传 */
  [key: string]: unknown;
}

/* ============================================================
 * Agent
 * ============================================================ */

export interface AgentItem {
  id: ID;
  project_id: ID;
  entity_id?: ID | null;
  role_type: string;
  status: string;
  goals_json?: Record<string, unknown> | null;
  beliefs_json?: Record<string, unknown> | null;
  traits_json?: Record<string, unknown> | null;
  knowledge_scope_json?: Record<string, unknown> | null;
  relations_json?: Record<string, unknown> | null;
  action_space_json?: Record<string, unknown> | null;
  persona_json?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface AgentInitRequest {
  mode?: LlmMode;
  max_agents?: number;
  provider?: string;
}

export interface AgentInitResponse {
  agents: AgentItem[];
  total: number;
  status: string;
  provider?: string;
}

export interface AgentCreateRequest {
  entity_id?: ID;
  role_type: string;
  goals_json?: Record<string, unknown>;
  beliefs_json?: Record<string, unknown>;
  traits_json?: Record<string, unknown>;
  knowledge_scope_json?: Record<string, unknown>;
  relations_json?: Record<string, unknown>;
  action_space_json?: Record<string, unknown>;
  persona_json?: Record<string, unknown>;
}

export interface AgentUpdateRequest {
  role_type?: string;
  status?: string;
  goals_json?: Record<string, unknown>;
  beliefs_json?: Record<string, unknown>;
  traits_json?: Record<string, unknown>;
  knowledge_scope_json?: Record<string, unknown>;
  relations_json?: Record<string, unknown>;
  action_space_json?: Record<string, unknown>;
  persona_json?: Record<string, unknown>;
}

export interface AgentDetailResponse {
  agent: AgentItem;
  memory_view?: Record<string, unknown> | null;
  beliefs_view?: Record<string, unknown> | null;
  trajectory?: AgentTrajectoryPoint[];
  rounds?: AgentSessionRound[];
}

export interface AgentTrajectoryPoint {
  round_no: number;
  state?: Record<string, unknown> | null;
  belief_hints?: Record<string, unknown> | null;
  [key: string]: unknown;
}

export interface AgentSessionRound {
  round_no: number;
  goals?: Record<string, unknown> | null;
  beliefs?: Record<string, unknown> | null;
  actions?: Record<string, unknown>[] | null;
  reflection?: Record<string, unknown> | null;
  /** 多方对话记录（7d474a9 引入） */
  dialogue_transcript?: Record<string, unknown>[] | null;
  llm_raw_plan?: string | null;
  llm_raw_reflection?: string | null;
  [key: string]: unknown;
}

export interface AgentMemoryResponse {
  agent_id: ID;
  episodic?: Record<string, unknown>[] | null;
  semantic?: Record<string, unknown>[] | null;
  [key: string]: unknown;
}

export interface AgentSessionsResponse {
  agent_id: ID;
  rounds: AgentSessionRound[];
}

export interface AgentInteractions {
  agents: { agent_id: ID; name: string }[];
  matrix: Record<string, Record<string, number>>;
  /** 后端可能返回更多字段 */
  [key: string]: unknown;
}

export interface PromoteToAgentRequest {
  entity_id: ID;
  role_type: string;
}

/* ============================================================
 * Simulation
 * ============================================================ */

export interface SimulationCreateRequest {
  run_name?: string;
  max_rounds?: number;
  provider?: string;
  mode?: LlmMode;
}

export interface SimulationCreateResponse {
  run_id: ID;
  status: string;
  current_round?: number;
  total_events?: number;
  provider?: string;
  elapsed_ms?: number;
}

export interface SimulationRunItem {
  id: ID;
  project_id: ID;
  run_name: string;
  status: string;
  current_round: number;
  max_rounds: number;
  parent_run_id?: ID | null;
  based_on_branch_id?: ID | null;
  stop_reason?: string | null;
  scenario_type?: string | null;
  provider?: string | null;
  config_json?: Record<string, unknown> | null;
  summary_json?: Record<string, unknown> | null;
  started_at?: string | null;
  finished_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorldStateItem {
  id: ID;
  run_id: ID;
  round_no: number;
  state_hash?: string | null;
  is_checkpoint?: boolean | null;
  branch_id?: ID | null;
  snapshot_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface SimulationRoundItem {
  round_no: number;
  state?: WorldStateItem | null;
  events: TimelineEventItem[];
}

export interface SimulationDetailResponse {
  run: SimulationRunItem;
  states: WorldStateItem[];
  events: TimelineEventItem[];
  scenario?: Record<string, unknown> | null;
  round_summaries: Record<string, unknown>[];
}

export interface SimulationRoundsResponse {
  run: SimulationRunItem;
  rounds: SimulationRoundItem[];
  round_summaries: Record<string, unknown>[];
}

export interface SimulationRoundDetailResponse {
  run: SimulationRunItem;
  round: SimulationRoundItem;
  summary?: Record<string, unknown> | null;
}

export interface SimulationRunUpdateRequest {
  run_name?: string;
}

/* ============================================================
 * Branch & Intervention
 * ============================================================ */

export interface BranchItem {
  id: ID;
  project_id: ID;
  run_id?: ID | null;
  parent_branch_id?: ID | null;
  name: string;
  description?: string | null;
  status: string;
  config_json?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface InterventionItem {
  id: ID;
  project_id: ID;
  run_id?: ID | null;
  target_round_no?: number | null;
  intervention_type: string;
  title: string;
  raw_input?: string | null;
  parsed_json?: Record<string, unknown> | null;
  status: string;
  created_at: string;
}

export interface InterventionCreateRequest {
  run_id?: ID;
  target_round_no?: number;
  intervention_type: string;
  title: string;
  raw_input?: string;
}

export interface InterventionApplyRequest {
  base_run_id?: ID;
  branch_name?: string;
}

export interface InterventionCreateResponse {
  intervention_id: ID;
  status: string;
}

export interface InterventionApplyResponse {
  branch_id: ID;
  run_id: ID;
  status: string;
}

/* ============================================================
 * Report
 * ============================================================ */

export type ReportType = "simple" | "detailed";

export interface ReportItem {
  id: ID;
  project_id: ID;
  run_id?: ID | null;
  title: string;
  report_type: ReportType;
  mode?: LlmMode | null;
  status: string;
  report_json?: Record<string, unknown> | null;
  markdown_content?: string | null;
  meta_json?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface ReportCreateRequest {
  run_id: ID;
  title?: string;
  report_type?: ReportType;
  mode?: LlmMode;
}

export interface ReportCreateResponse {
  report_id: ID;
  status: string;
}

export interface ReportChatRequest {
  message: string;
  mode?: LlmMode;
}

export interface ReportChatResponse {
  answer: string;
  citations?: Record<string, unknown>[];
  source_method?: string;
  meta?: Record<string, unknown> | null;
}

/* ============================================================
 * LLM (Provider / Model / Routing)
 * ============================================================ */

export type LlmTaskType =
  | "extract"
  | "graph_judge"
  | "agent_init"
  | "dialogue"
  | "simulation_decision"
  | "simulation_plan"
  | "simulation_reflection"
  | "report_builder"
  | "report_chat"
  | string;

export interface LlmProvider {
  id: ID;
  code: string;
  name: string;
  provider_kind: string;
  transport_kind: string;
  endpoint_type?: string | null;
  base_url?: string | null;
  api_key_masked?: string | null;
  enabled: boolean;
  health_status?: string | null;
  meta_json?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface LlmProviderCreateRequest {
  code: string;
  name: string;
  provider_kind: string;
  transport_kind: string;
  endpoint_type?: string;
  base_url?: string;
  api_key?: string;
  enabled?: boolean;
  meta_json?: Record<string, unknown>;
}

export interface LlmProviderUpdateRequest {
  name?: string;
  base_url?: string;
  api_key?: string;
  enabled?: boolean;
  meta_json?: Record<string, unknown>;
}

export interface LlmModel {
  id: ID;
  provider_id: ID;
  model_code: string;
  display_name?: string | null;
  base_url_override?: string | null;
  api_key_masked?: string | null;
  enabled: boolean;
  context_window?: number | null;
  max_output_tokens?: number | null;
  meta_json?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface LlmModelCreateRequest {
  provider_id: ID;
  model_code: string;
  display_name?: string;
  base_url_override?: string;
  api_key?: string;
  enabled?: boolean;
  context_window?: number;
  max_output_tokens?: number;
  meta_json?: Record<string, unknown>;
}

export interface LlmModelUpdateRequest {
  display_name?: string;
  base_url_override?: string;
  api_key?: string;
  enabled?: boolean;
  context_window?: number;
  max_output_tokens?: number;
  meta_json?: Record<string, unknown>;
}

export interface ModelCatalogItem {
  model_code: string;
  display_name?: string | null;
  context_window?: number | null;
  meta?: Record<string, unknown> | null;
}

export interface DiscoverModelsRequest {
  import_all?: boolean;
  overwrite_existing?: boolean;
  mark_new_enabled?: boolean;
  max_items?: number;
}

export interface DiscoverModelsResponse {
  imported: number;
  skipped: number;
  total_seen: number;
}

export interface SyncModelsResponse {
  updated: number;
  total: number;
}

export interface ConnectivityTestResponse {
  ok: boolean;
  message?: string;
  latency_ms?: number;
}

export type RoutingActionType = "route" | "inherit" | "deny";

export interface LlmRoutingPolicy {
  id: ID;
  task_type: LlmTaskType;
  mode?: LlmMode | null;
  project_id?: ID | null;
  priority: number;
  action_type: RoutingActionType;
  enabled: boolean;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface LlmRoutingPolicyCreateRequest {
  task_type: LlmTaskType;
  mode?: LlmMode;
  project_id?: ID;
  priority?: number;
  action_type?: RoutingActionType;
  enabled?: boolean;
  notes?: string;
}

export interface LlmRoutingPolicyUpdateRequest {
  priority?: number;
  action_type?: RoutingActionType;
  enabled?: boolean;
  notes?: string;
}

export interface LlmRoutingCandidate {
  id: ID;
  policy_id: ID;
  model_id: ID;
  position: number;
  weight?: number | null;
  enabled: boolean;
  meta_json?: Record<string, unknown> | null;
}

export interface LlmRoutingCandidateCreateRequest {
  policy_id: ID;
  model_id: ID;
  position?: number;
  weight?: number;
  enabled?: boolean;
}

export interface LlmRoutingCandidateUpdateRequest {
  position?: number;
  weight?: number;
  enabled?: boolean;
}

export interface LlmResolveResult {
  policy?: LlmRoutingPolicy | null;
  model?: LlmModel | null;
  provider?: LlmProvider | null;
  fallback_chain: { model: LlmModel; weight?: number }[];
  notes?: string | null;
}

export interface LlmResolvePreviewRequest {
  task_type: LlmTaskType;
  mode?: LlmMode;
  project_id?: ID;
  include_disabled_policies?: boolean;
}

/* ============================================================
 * Scenario Control Plane
 * ============================================================ */

export interface ScenarioDefinition {
  id: ID;
  scenario_type: string;
  name: string;
  description?: string | null;
  enabled: boolean;
  status: "draft" | "published" | string;
  version_no: number;
  config_json?: Record<string, unknown> | null;
  meta_json?: Record<string, unknown> | null;
  published_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ScenarioCreateRequest {
  scenario_type: string;
  name: string;
  description?: string;
  enabled?: boolean;
  config_json?: Record<string, unknown>;
}

export interface ScenarioUpdateRequest {
  name?: string;
  description?: string;
  enabled?: boolean;
  config_json?: Record<string, unknown>;
}

export interface ScenarioValidateResponse {
  ok: boolean;
  field_errors?: Record<string, string[]>;
  message?: string;
}

export interface ScenarioPublishResponse {
  scenario_id: ID;
  version_no: number;
  published_at: string;
  status: string;
}

/* 子资源（5 类） */
export interface ScenarioRoleTemplate {
  id: ID;
  scenario_id: ID;
  role_type: string;
  display_name?: string | null;
  entity_match_rules?: Record<string, unknown> | null;
  config_json?: Record<string, unknown> | null;
  position: number;
}

export interface ScenarioRule {
  id: ID;
  scenario_id: ID;
  rule_code: string;
  description?: string | null;
  config_json?: Record<string, unknown> | null;
  enabled: boolean;
}

export interface ScenarioInteractionTemplate {
  id: ID;
  scenario_id: ID;
  template_code: string;
  description?: string | null;
  config_json?: Record<string, unknown> | null;
  enabled: boolean;
}

export interface ScenarioGraphPolicy {
  id: ID;
  scenario_id: ID;
  policy_code: string;
  description?: string | null;
  config_json?: Record<string, unknown> | null;
  enabled: boolean;
}

export interface ScenarioReportTemplate {
  id: ID;
  scenario_id: ID;
  template_code: string;
  display_name?: string | null;
  config_json?: Record<string, unknown> | null;
  enabled: boolean;
}

export interface ScenarioSubResourceCreateRequest {
  /** 各子资源公共字段，类型由后端按 endpoint 收窄 */
  [key: string]: unknown;
}

/* ============================================================
 * Observability
 * ============================================================ */

export interface LlmCallTrace {
  trace_id: ID;
  task_type: LlmTaskType;
  mode?: LlmMode | null;
  provider_code?: string | null;
  model_code?: string | null;
  status: "success" | "failure" | string;
  latency_ms?: number | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
  cache_hit?: boolean | null;
  fallback_used?: boolean | null;
  error_code?: string | null;
  error_message?: string | null;
  project_id?: ID | null;
  run_id?: ID | null;
  meta_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface SimulationMetrics {
  run_id: ID;
  decision_ms?: number | null;
  rule_ms?: number | null;
  interaction_ms?: number | null;
  event_ms?: number | null;
  graph_judge_ms?: number | null;
  state_update_ms?: number | null;
  graph_update_source_counts?: Record<string, number> | null;
  fallback_counts?: Record<string, number> | null;
  rounds?: number | null;
  [key: string]: unknown;
}

export interface ScenarioConfigError {
  id: ID;
  scenario_id?: ID | null;
  code: string;
  message?: string | null;
  field_errors?: Record<string, string[]> | null;
  created_at: string;
}

/* ============================================================
 * SSE 流事件类型
 * ============================================================ */

/** 抽取流事件 */
export type ExtractStreamEvent =
  | { event: "node_added"; data: { id: string; label: string; type?: string; properties?: Record<string, unknown> } }
  | { event: "edge_added"; data: { id: string; source: string; target: string; label?: string; type?: string } }
  | { event: "batch_complete"; data: { batch_no: number; processed: number; total?: number; message?: string } }
  | { event: "done"; data: ExtractResponse }
  | { event: "error"; data: { detail: string; status_code?: number } }
  | { event: "end"; data: unknown }
  | { event: string; data: unknown };

/** 仿真流事件 */
export type SimulationStreamEvent =
  | { event: "simulation_started"; data: { project_id: ID } }
  | { event: "round_started"; data: { round_no: number } }
  | { event: "decision_results"; data: { round_no: number; decisions: Record<string, unknown>[] } }
  | { event: "round_completed"; data: { round_no: number; state?: WorldStateItem; events?: TimelineEventItem[]; round_summary?: Record<string, unknown> } }
  | { event: "simulation_result"; data: { result: { run_id: ID; [key: string]: unknown } } }
  | { event: "error"; data: { detail: string; status_code?: number } }
  | { event: "end"; data: unknown }
  | { event: string; data: unknown };

/** 报告问答流事件 */
export type ReportChatStreamEvent =
  | { event: "token"; data: { delta: string } | string }
  | { event: "done"; data: { citations?: Record<string, unknown>[]; source_method?: string } }
  | { event: "error"; data: { message: string } }
  | { event: string; data: unknown };
