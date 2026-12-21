/**
 * 工业推演（Industry Workbench）API 客户端。
 *
 * 只封装后端 `/api/v1/projects/{project_id}/industry` 的规则推演能力：
 * 草稿 → 冻结 → 比较 → 规则复核 → 人工决策 → 行动项 → 实际结果 → 报告。
 * 后端提供规则复核与可选 AI 复核；本页面默认提交 rules。
 */

import type { GraphData } from "@/lib/api";

const API_BASE: string = (import.meta.env.VITE_API_BASE as string | undefined) || "/api/v1";
const API_KEY: string | undefined = import.meta.env.VITE_API_KEY as string | undefined;

// ─────────────────────────────────────────────────────────────────────────────
// 错误解析
// ─────────────────────────────────────────────────────────────────────────────

export class IndustryApiError extends Error {
  status: number;
  code?: string;
  detail?: unknown;
  constructor(message: string, opts: { status: number; code?: string; detail?: unknown }) {
    super(message);
    this.name = "IndustryApiError";
    this.status = opts.status;
    this.code = opts.code;
    this.detail = opts.detail;
  }
}

/** 把 FastAPI 的 detail（string / list / 领域对象）转换成可读中文。 */
export function describeDetail(detail: unknown, status = 0): string {
  const fallback = status ? `请求失败（HTTP ${status}）` : "请求失败，请稍后重试";
  if (detail == null) return fallback;
  if (typeof detail === "string") return detail.trim() || fallback;
  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const o = item as Record<string, unknown>;
          const loc = Array.isArray(o.loc)
            ? o.loc.filter((x) => x !== "body" && x !== "query" && x !== "path").join(".")
            : "";
          const msg = typeof o.msg === "string" ? o.msg : typeof o.message === "string" ? o.message : "";
          if (loc && msg) return `${loc}：${msg}`;
          return msg || JSON.stringify(o);
        }
        return String(item);
      })
      .filter(Boolean);
    return parts.length ? parts.join("；") : fallback;
  }
  if (typeof detail === "object") {
    const o = detail as Record<string, unknown>;
    const base =
      typeof o.message === "string"
        ? o.message
        : typeof o.msg === "string"
          ? o.msg
          : typeof o.detail === "string"
            ? o.detail
            : "";
    const extras: string[] = [];
    if (Array.isArray(o.issues)) {
      for (const it of o.issues) {
        if (typeof it === "string") extras.push(it);
        else if (it && typeof it === "object") {
          const r = it as Record<string, unknown>;
          const path = typeof r.path === "string" ? r.path : "";
          const msg = typeof r.message === "string" ? r.message : "";
          extras.push(path && msg ? `${path}：${msg}` : msg || path);
        }
      }
    }
    if (Array.isArray(o.reasons)) {
      for (const it of o.reasons) {
        if (typeof it === "string") extras.push(it);
        else if (it && typeof it === "object") {
          const r = it as Record<string, unknown>;
          if (typeof r.message === "string") extras.push(r.message);
        }
      }
    }
    if (Array.isArray(o.fields)) {
      const names = o.fields
        .map((it) => {
          if (typeof it === "string") return it;
          if (it && typeof it === "object") {
            const r = it as Record<string, unknown>;
            return typeof r.label === "string" ? r.label : typeof r.path === "string" ? r.path : "";
          }
          return "";
        })
        .filter(Boolean);
      if (names.length) extras.push(`需确认字段：${names.join("、")}`);
    }
    if (Array.isArray(o.conflicts)) {
      for (const it of o.conflicts) {
        if (typeof it === "string") extras.push(it);
        else if (it && typeof it === "object") {
          const r = it as Record<string, unknown>;
          if (typeof r.message === "string") extras.push(r.message);
        }
      }
    }
    if (Array.isArray(o.dependencies) && o.dependencies.length) {
      extras.push(`未完成的依赖：${o.dependencies.join("、")}`);
    }
    if (Array.isArray(o.event_ids) && o.event_ids.length) {
      extras.push(`涉及事件：${o.event_ids.join("、")}`);
    }
    if (o.current_revision != null) extras.push(`当前草稿版本：rev ${String(o.current_revision)}`);
    const seen = new Set<string>();
    const merged = [base, ...extras].filter((x): x is string => Boolean(x) && !seen.has(x) && Boolean(seen.add(x)));
    if (merged.length) return merged.join("；");
    try {
      const s = JSON.stringify(o);
      if (s && s !== "{}") return s;
    } catch {
      // ignore
    }
    return fallback;
  }
  return String(detail) || fallback;
}

function extractError(status: number, rawText: string): IndustryApiError {
  let payload: unknown = null;
  if (rawText) {
    try {
      payload = JSON.parse(rawText);
    } catch {
      payload = rawText;
    }
  }
  let detail: unknown = payload;
  if (payload && typeof payload === "object" && !Array.isArray(payload) && "detail" in payload) {
    detail = (payload as { detail: unknown }).detail;
  }
  let code: string | undefined;
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    const c = (detail as Record<string, unknown>).code;
    if (typeof c === "string") code = c;
  }
  if (!code && payload && typeof payload === "object" && !Array.isArray(payload)) {
    const c = (payload as Record<string, unknown>).code;
    if (typeof c === "string" && c !== "0") code = c;
  }
  const message = describeDetail(detail, status);
  return new IndustryApiError(message, { status, code, detail });
}

// ─────────────────────────────────────────────────────────────────────────────
// API 响应类型（对齐后端序列化函数）
// ─────────────────────────────────────────────────────────────────────────────

export interface IndustryTemplate {
  code: string;
  title: string;
  industry: string;
  event: string;
  product: string;
  unit: string;
  resource: string;
  ru: string;
  synthetic: boolean;
  source_count: number;
}

export interface IndustrySource {
  id: string;
  span_key?: string;
  label: string;
  source_ref?: string;
  excerpt?: string;
  status?: string;
  locator?: Record<string, unknown>;
  locator_json?: Record<string, unknown>;
}

export interface IndustryFieldStateField {
  path: string;
  label: string;
  status: string;
  source_ids?: string[];
}

export interface IndustryConflict {
  id?: string;
  field?: string;
  status?: string;
  choice?: string;
  source?: string;
  message?: string;
  [key: string]: unknown;
}

export interface IndustryFieldState {
  fields: IndustryFieldStateField[];
  conflicts?: IndustryConflict[];
  unstructured_assumptions?: unknown[];
  document_count?: number;
  [key: string]: unknown;
}

export interface IndustryAssumption {
  field?: string;
  label?: string;
  note?: string;
  [key: string]: unknown;
}

export interface IndustryIssue {
  path?: string;
  code?: string;
  message?: string;
  [key: string]: unknown;
}

export interface IndustryScenarioEvent {
  id: string;
  title?: string;
  target?: string;
  quantity?: number;
  source_id?: string;
  [key: string]: unknown;
}

export interface IndustryOrderObject {
  order_id?: string;
  client?: string;
  priority?: number;
  demand?: number;
  [key: string]: unknown;
}

export interface IndustryScenario {
  code?: string;
  industry?: string;
  title?: string;
  event?: string;
  product?: string;
  unit?: string;
  resource?: string;
  ru?: string;
  origin?: string;
  plant?: string;
  clients?: string[];
  orders?: Array<number | IndustryOrderObject>;
  finished?: number;
  book?: number;
  blocked?: number;
  incoming?: number;
  rate?: number;
  cap?: number;
  budget?: number;
  b?: string;
  c?: string;
  offer?: number[];
  price?: number[];
  shock?: number;
  change?: string;
  note?: string;
  role?: string;
  task?: string;
  condition?: string;
  events?: IndustryScenarioEvent[];
  _synthetic?: boolean;
  synthetic_notice?: string;
  [key: string]: unknown;
}

export interface IndustryDraft {
  id: string;
  project_id: string;
  template_code: string;
  title: string;
  goal?: string;
  mode?: string;
  status: string;
  revision: number;
  data: IndustryScenario;
  sources: IndustrySource[] | null;
  field_state: IndustryFieldState | null;
  assumptions: IndustryAssumption[] | null;
  document_ids?: string[];
  validation?: { valid?: boolean; issues?: IndustryIssue[] } | null;
  synthetic?: boolean;
  created_by?: string;
  updated_by?: string;
  created_at?: string;
  updated_at?: string;
}

export interface IndustryState {
  id: string;
  snapshot_id: string;
  project_id?: string;
  parent_state_id?: string | null;
  state_key: string;
  label: string;
  event_ids: string[];
  created_by?: string;
  created_at?: string;
}

export interface IndustrySnapshot {
  id: string;
  project_id: string;
  draft_id?: string;
  template_code: string;
  version: number;
  rules_version?: string;
  data: IndustryScenario;
  sources?: IndustrySource[] | null;
  assumptions?: IndustryAssumption[] | null;
  field_state?: IndustryFieldState | null;
  created_by?: string;
  frozen_at?: string;
  source_hash?: string;
  states?: IndustryState[];
  synthetic?: boolean;
}

export interface IndustryOptionAllocation {
  order_id: string;
  client?: string;
  priority?: number | string;
  demand: number;
  allocated: number;
  gap: number;
}

export interface IndustryFormula {
  label: string;
  expression: string;
  value: number;
  unit?: string;
  source_ids?: string[];
}

export interface IndustryReason {
  code?: string;
  message?: string;
  [key: string]: unknown;
}

export interface IndustryOption {
  code: string;
  title?: string;
  delivery: number;
  gap: number;
  cost_fen: number;
  eligible: boolean;
  rank?: number | null;
  recommended?: boolean;
  allocation?: IndustryOptionAllocation[];
  formulas?: IndustryFormula[];
  reasons?: IndustryReason[];
  incremental_quantity?: number;
  incremental_unit?: string;
  unit_price_yuan?: number;
  cost_yuan?: number;
  new_output?: number;
  fulfillment_rate?: number;
  blocked_by_budget?: boolean;
  fixed_index?: number | null;
  [key: string]: unknown;
}

export interface IndustryBasis {
  demand?: number;
  finished?: number;
  book?: number;
  blocked?: number;
  incoming?: number;
  net_resource?: number;
  base_resource?: number;
  rate?: number;
  capacity?: number;
  unit?: string;
  resource_unit?: string;
  [key: string]: unknown;
}

export interface IndustryAppliedEvent {
  id: string;
  title?: string;
  target?: string;
  quantity?: number;
  source_id?: string;
}

export interface IndustryComparisonResult {
  schema_version?: string;
  rules_version?: string;
  scenario_code?: string;
  title?: string;
  conditions?: { budget_fen?: number; event_ids?: string[] };
  basis?: IndustryBasis;
  orders?: Array<Record<string, unknown>>;
  options?: IndustryOption[];
  recommended?: string | null;
  recommendation_reason?: string;
  applied_events?: IndustryAppliedEvent[];
  exclusion_groups?: Array<{ code?: string; option_codes?: string[]; rule?: string; [key: string]: unknown }>;
  assumptions?: string[];
  [key: string]: unknown;
}

export interface IndustryComparisonConditions {
  budget_fen: number;
  event_ids: string[];
  state_label?: string;
  state_id?: string;
}

export interface IndustryComparison {
  id: string;
  project_id: string;
  snapshot_id: string;
  state_id: string;
  source_state_id?: string | null;
  parent_comparison_id?: string | null;
  condition_key?: string;
  conditions: IndustryComparisonConditions;
  objective?: string[];
  mode?: string;
  revision?: number;
  recommended_code?: string | null;
  rules_version?: string;
  result: IndustryComparisonResult;
  created_by?: string;
  created_at?: string;
}

export interface IndustryProposal {
  role: string;
  stance?: string;
  question?: string;
  text?: string;
  basis?: unknown;
  source_ids?: string[];
}

export interface IndustryReview {
  id: string;
  comparison_id: string;
  mode: string;
  status?: string;
  proposals: IndustryProposal[];
  notice?: string | null;
  model_name?: string | null;
  usage?: Record<string, unknown> | null;
  created_by?: string;
  created_at?: string;
}

export interface IndustryAction {
  id: string;
  decision_id: string;
  kind?: string;
  title: string;
  owner?: string | null;
  due_at?: string | null;
  status: string;
  dependencies?: string[];
  detail?: Record<string, unknown> | null;
  created_at?: string;
  updated_at?: string;
}

export interface IndustryOutcomeBatch {
  batch_id?: string;
  reported_at?: string;
  actual_delivery: number;
  actual_cost_fen: number | null;
  reason?: string | null;
  orders?: Array<Record<string, unknown>>;
  [key: string]: unknown;
}

export interface IndustryOutcomeSummary {
  decision_id: string;
  predicted?: { delivery?: number; cost_fen?: number };
  latest?: IndustryOutcomeBatch | null;
  history?: IndustryOutcomeBatch[];
  variance?: { delivery?: number; cost_fen?: number | null } | null;
  notice?: string;
}

export interface IndustryDecision {
  id: string;
  project_id: string;
  comparison_id: string;
  snapshot_id?: string;
  option_code: string;
  recommended_code?: string | null;
  reason?: string;
  operator?: string;
  status?: string;
  revision?: number;
  result?: IndustryComparisonResult;
  actions: IndustryAction[];
  created_by?: string;
  created_at?: string;
  outcome_summary?: IndustryOutcomeSummary | null;
}

export interface IndustryComparisonDetail extends IndustryComparison {
  reviews: IndustryReview[];
  decision: IndustryDecision | null;
}

export interface IndustryReportSummary {
  id: string;
  decision_id: string;
  title: string;
  format?: string;
  created_at?: string;
}

export interface IndustryReport extends IndustryReportSummary {
  comparison_id?: string;
  content_markdown: string;
  created_by?: string;
}

export interface IndustryAuditEvent {
  id: string;
  actor?: string;
  action: string;
  entity_type?: string;
  entity_id?: string;
  detail?: Record<string, unknown> | null;
  created_at?: string;
}

export interface IndustryCapabilities {
  rules_engine: boolean;
  ai_provider_configured: boolean;
  pdf_dependency_available: boolean;
}

export interface IndustryOverview {
  templates: IndustryTemplate[];
  drafts: IndustryDraft[];
  snapshots: IndustrySnapshot[];
  comparisons: IndustryComparison[];
  decisions: IndustryDecision[];
  reports: IndustryReportSummary[];
  audit: IndustryAuditEvent[];
  capabilities: IndustryCapabilities;
  notice?: string;
}

export interface IndustryGraphSeedResult {
  template_code: string;
  seeded: boolean;
  document_count: number;
  graph: GraphData;
  created_nodes?: number;
  updated_nodes?: number;
  created_edges?: number;
  updated_edges?: number;
  evidence_coverage?: Array<{
    code: string;
    label?: string;
    source?: string;
    document_id?: string;
    node_count?: number;
  }>;
}

export interface IndustryFreezeResult {
  snapshot: IndustrySnapshot;
  state: IndustryState;
  sources: IndustrySource[];
}

export interface IndustryDraftPatch {
  revision: number;
  data?: Record<string, unknown>;
  title?: string;
  goal?: string;
  mode?: string;
  field_state?: Record<string, unknown>;
  assumptions?: IndustryAssumption[];
}

export interface IndustryComparisonCreate {
  snapshot_id: string;
  source_state_id?: string | null;
  conditions: { budget_fen: number; event_ids: string[] };
  option_codes?: string[];
  objective?: string[];
  mode?: string;
}

export interface IndustryReviewCreate {
  mode?: "rules" | "ai";
  visible_roles?: string[];
  question?: string;
}

export interface IndustryDecisionCreate {
  comparison_id: string;
  expected_revision: number;
  option_code: string;
  reason?: string;
}

export interface IndustryActionPatch {
  status?: string;
  owner?: string;
  due_at?: string;
  dependency_json?: string[];
}

export interface IndustryOutcomeCreate {
  order_deliveries?: Array<{ order_id?: string; actual_delivery: number; reason?: string }>;
  actual_delivery?: number;
  actual_cost_fen?: number;
  reason?: string;
  note?: string;
}

// ─────────────────────────────────────────────────────────────────────────────
// 请求基础设施
// ─────────────────────────────────────────────────────────────────────────────

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra ?? {}) };
  if (API_KEY) headers["X-API-Key"] = API_KEY;
  return headers;
}

/** 生成幂等键；用于比较、决策和结果登记，重试同一操作时应复用同一个 key。 */
export function idempotencyKey(prefix = "industry"): string {
  let suffix: string;
  try {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      suffix = crypto.randomUUID();
    } else {
      suffix = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
    }
  } catch {
    suffix = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
  }
  return `${prefix}-${suffix}`;
}

interface ApiEnvelope<T> {
  code?: number;
  message?: string;
  data?: T;
  detail?: unknown;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: authHeaders({
        ...(init.body != null ? { "Content-Type": "application/json" } : {}),
        ...((init.headers as Record<string, string> | undefined) ?? {}),
      }),
    });
  } catch (err) {
    const reason = err instanceof Error ? err.message : String(err);
    throw new IndustryApiError(`无法连接后端服务：${reason}`, { status: 0 });
  }
  const rawText = await res.text().catch(() => "");
  if (!res.ok) {
    throw extractError(res.status, rawText);
  }
  let payload: ApiEnvelope<T> | T | null = null;
  if (rawText) {
    try {
      payload = JSON.parse(rawText) as ApiEnvelope<T> | T;
    } catch {
      throw new IndustryApiError("后端返回了无法解析的数据", { status: res.status });
    }
  }
  if (payload && typeof payload === "object" && !Array.isArray(payload) && "code" in payload) {
    const env = payload as ApiEnvelope<T>;
    if (env.code !== 0) {
      throw new IndustryApiError(describeDetail(env, res.status), {
        status: res.status,
        code: typeof env.code === "number" ? String(env.code) : undefined,
        detail: env,
      });
    }
    return env.data as T;
  }
  return payload as T;
}

// ─────────────────────────────────────────────────────────────────────────────
// 工具函数
// ─────────────────────────────────────────────────────────────────────────────

/** 元 → 分（四舍五入为整数分）。 */
export function yuanToFen(yuan: number): number {
  return Math.round(yuan * 100);
}

/** 分 → 元显示（保留两位小数）。 */
export function fenToYuan(fen: number | null | undefined): string {
  if (fen == null || Number.isNaN(Number(fen))) return "—";
  return (Number(fen) / 100).toFixed(2);
}

/** 从场景数据推导可注入事件目录（模板用 shock/change 描述 E05）。 */
export function scenarioEvents(data: IndustryScenario | undefined | null): IndustryScenarioEvent[] {
  if (!data) return [];
  if (Array.isArray(data.events) && data.events.length > 0) {
    return data.events.filter((e) => e && typeof e.id === "string");
  }
  if (data.shock != null && Number.isFinite(Number(data.shock))) {
    const quantity = Number(data.shock);
    if (quantity > 0) {
      return [
        {
          id: "E05",
          title: data.change || "突发事件（E05）",
          target: "B",
          quantity,
          source_id: "E05",
        },
      ];
    }
  }
  return [];
}

/** 把订单数组（数字或对象）整理成统一的展示行。 */
export function normalizedOrders(
  orders: Array<number | IndustryOrderObject> | undefined,
  clients?: string[],
): Array<{ order_id: string; client: string; priority: number; demand: number }> {
  if (!Array.isArray(orders)) return [];
  return orders.map((o, idx) => {
    if (typeof o === "number") {
      return {
        order_id: `O${idx + 1}`,
        client: clients?.[idx] ?? `客户 ${idx + 1}`,
        priority: idx + 1,
        demand: o,
      };
    }
    const obj = (o ?? {}) as IndustryOrderObject;
    return {
      order_id: obj.order_id ?? `O${idx + 1}`,
      client: obj.client ?? clients?.[idx] ?? `客户 ${idx + 1}`,
      priority: Number(obj.priority ?? idx + 1),
      demand: Number(obj.demand ?? 0),
    };
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// API 方法
// ─────────────────────────────────────────────────────────────────────────────

function base(projectId: string): string {
  return `/projects/${encodeURIComponent(projectId)}/industry`;
}

function withKey(key?: string): Record<string, string> {
  return key ? { "Idempotency-Key": key } : {};
}

export const industryApi = {
  overview(projectId: string): Promise<IndustryOverview> {
    return request<IndustryOverview>(`${base(projectId)}/overview`);
  },

  seedGraph(projectId: string): Promise<IndustryGraphSeedResult> {
    return request<IndustryGraphSeedResult>(`${base(projectId)}/hb01/graph`, {
      method: "POST",
    });
  },

  templates(projectId: string): Promise<IndustryTemplate[]> {
    return request<IndustryTemplate[]>(`${base(projectId)}/templates`);
  },

  listDrafts(projectId: string): Promise<IndustryDraft[]> {
    return request<IndustryDraft[]>(`${base(projectId)}/drafts`);
  },

  createDraft(projectId: string, templateCode: string): Promise<IndustryDraft> {
    return request<IndustryDraft>(`${base(projectId)}/drafts`, {
      method: "POST",
      body: JSON.stringify({ template_code: templateCode }),
    });
  },

  getDraft(projectId: string, draftId: string): Promise<IndustryDraft> {
    return request<IndustryDraft>(`${base(projectId)}/drafts/${encodeURIComponent(draftId)}`);
  },

  patchDraft(projectId: string, draftId: string, patch: IndustryDraftPatch): Promise<IndustryDraft> {
    return request<IndustryDraft>(`${base(projectId)}/drafts/${encodeURIComponent(draftId)}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  },

  /** 冻结草稿生成不可变版本（V1）与起点状态（S0）。 */
  freezeDraft(
    projectId: string,
    draftId: string,
    body: { revision: number; assumptions?: IndustryAssumption[]; confirm: boolean },
  ): Promise<IndustryFreezeResult> {
    return request<IndustryFreezeResult>(`${base(projectId)}/drafts/${encodeURIComponent(draftId)}/freeze`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  listSnapshots(projectId: string): Promise<IndustrySnapshot[]> {
    return request<IndustrySnapshot[]>(`${base(projectId)}/snapshots`);
  },

  getSnapshot(projectId: string, snapshotId: string): Promise<IndustrySnapshot> {
    return request<IndustrySnapshot>(`${base(projectId)}/snapshots/${encodeURIComponent(snapshotId)}`);
  },

  listComparisons(projectId: string, snapshotId?: string): Promise<IndustryComparison[]> {
    const qs = snapshotId ? `?snapshot_id=${encodeURIComponent(snapshotId)}` : "";
    return request<IndustryComparison[]>(`${base(projectId)}/comparisons${qs}`);
  },

  getComparison(projectId: string, comparisonId: string): Promise<IndustryComparisonDetail> {
    return request<IndustryComparisonDetail>(`${base(projectId)}/comparisons/${encodeURIComponent(comparisonId)}`);
  },

  /** 发起 A/B/C 三案比较，使用规则引擎计算。 */
  createComparison(
    projectId: string,
    payload: IndustryComparisonCreate,
    key?: string,
  ): Promise<IndustryComparison> {
    return request<IndustryComparison>(`${base(projectId)}/comparisons`, {
      method: "POST",
      headers: withKey(key),
      body: JSON.stringify({
        snapshot_id: payload.snapshot_id,
        source_state_id: payload.source_state_id ?? null,
        conditions: payload.conditions,
        option_codes: payload.option_codes ?? ["A", "B", "C"],
        objective: payload.objective ?? ["min_shortfall", "min_incremental_cost"],
        mode: payload.mode ?? "rules",
      }),
    });
  },

  /** 运行规则复核。当前后端仅实现规则复核；前端始终传 rules。 */
  createReview(
    projectId: string,
    comparisonId: string,
    payload: IndustryReviewCreate,
  ): Promise<IndustryReview> {
    return request<IndustryReview>(
      `${base(projectId)}/comparisons/${encodeURIComponent(comparisonId)}/review`,
      {
        method: "POST",
        body: JSON.stringify({
          mode: "rules",
          visible_roles: payload.visible_roles,
          question: payload.question || undefined,
        }),
      },
    );
  },

  /** 采纳 eligible 方案，生成决策回执与行动清单。 */
  createDecision(
    projectId: string,
    payload: IndustryDecisionCreate,
    key?: string,
  ): Promise<IndustryDecision> {
    return request<IndustryDecision>(`${base(projectId)}/decisions`, {
      method: "POST",
      headers: withKey(key),
      body: JSON.stringify(payload),
    });
  },

  patchAction(projectId: string, actionId: string, patch: IndustryActionPatch): Promise<IndustryAction> {
    return request<IndustryAction>(`${base(projectId)}/actions/${encodeURIComponent(actionId)}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  },

  getOutcomes(projectId: string, decisionId: string): Promise<IndustryOutcomeSummary> {
    return request<IndustryOutcomeSummary>(
      `${base(projectId)}/decisions/${encodeURIComponent(decisionId)}/outcomes`,
    );
  },

  recordOutcome(
    projectId: string,
    decisionId: string,
    payload: IndustryOutcomeCreate,
    key?: string,
  ): Promise<IndustryOutcomeSummary> {
    return request<IndustryOutcomeSummary>(
      `${base(projectId)}/decisions/${encodeURIComponent(decisionId)}/outcomes`,
      { method: "POST", headers: withKey(key), body: JSON.stringify(payload) },
    );
  },

  listReports(projectId: string): Promise<IndustryReportSummary[]> {
    return request<IndustryReportSummary[]>(`${base(projectId)}/reports`);
  },

  createReport(projectId: string, decisionId: string): Promise<IndustryReport> {
    return request<IndustryReport>(
      `${base(projectId)}/decisions/${encodeURIComponent(decisionId)}/reports`,
      { method: "POST", body: JSON.stringify({ format: "markdown" }) },
    );
  },

  getAudit(projectId: string): Promise<IndustryAuditEvent[]> {
    return request<IndustryAuditEvent[]>(`${base(projectId)}/audit`);
  },

  /** 下载报告（markdown / pdf）。失败时抛出已解析的可读错误，绝不假装成功。 */
  async downloadReport(
    projectId: string,
    reportId: string,
    format: "markdown" | "pdf",
  ): Promise<{ blob: Blob; filename: string; contentType: string }> {
    let res: Response;
    try {
      res = await fetch(
        `${API_BASE}${base(projectId)}/reports/${encodeURIComponent(reportId)}/download?format=${format}`,
        { method: "GET", headers: authHeaders() },
      );
    } catch (err) {
      const reason = err instanceof Error ? err.message : String(err);
      throw new IndustryApiError(`下载报告失败：${reason}`, { status: 0 });
    }
    if (!res.ok) {
      const text = await res.text().catch(() => "");
      const err = extractError(res.status, text);
      // 下载接口是 raw bytes；错误响应体可能是 JSON 也可能是纯文本。
      if (!err.message || err.message === `请求失败（HTTP ${res.status}）`) {
        const cleaned = text.trim();
        if (cleaned) {
          throw new IndustryApiError(`下载报告失败（HTTP ${res.status}）：${cleaned.slice(0, 300)}`, {
            status: res.status,
            code: err.code,
            detail: err.detail,
          });
        }
        throw new IndustryApiError(`下载报告失败（HTTP ${res.status}）`, { status: res.status });
      }
      throw err;
    }
    const blob = await res.blob();
    const cd = res.headers.get("Content-Disposition") || "";
    let filename = "";
    const utf8 = cd.match(/filename\*=UTF-8''([^;]+)/i);
    if (utf8) {
      try {
        filename = decodeURIComponent(utf8[1]);
      } catch {
        filename = utf8[1];
      }
    }
    if (!filename) {
      const plain = cd.match(/filename="?([^";]+)"?/i);
      if (plain) filename = plain[1];
    }
    if (!filename) {
      const stamp = new Date().toISOString().slice(0, 10);
      filename = `industry-report-${reportId.slice(0, 8)}-${stamp}.${format === "pdf" ? "pdf" : "md"}`;
    }
    return { blob, filename, contentType: res.headers.get("Content-Type") || "" };
  },
};

export default industryApi;
