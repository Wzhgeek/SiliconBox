import { useRef, useState } from "react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ClipboardCheck,
  Download,
  Eraser,
  Eye,
  Factory,
  FileText,
  Loader2,
  Play,
  Plus,
  RefreshCw,
  Save,
  ShieldAlert,
  ShieldCheck,
  Snowflake,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";
import ChatMarkdown from "@/components/ChatMarkdown";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import {
  fenToYuan,
  idempotencyKey,
  industryApi,
  normalizedOrders,
  scenarioEvents,
  yuanToFen,
} from "@/lib/industry-api";
import type {
  IndustryAction,
  IndustryAssumption,
  IndustryComparison,
  IndustryDraft,
  IndustryDraftPatch,
  IndustryOption,
  IndustryOutcomeSummary,
  IndustryReportSummary,
  IndustryScenario,
  IndustrySnapshot,
  IndustrySource,
} from "@/lib/industry-api";
import { cn, formatDate } from "@/lib/utils";

// ─────────────────────────────────────────────────────────────────────────────
// 展示常量与小组件
// ─────────────────────────────────────────────────────────────────────────────

const FIELD_STATUS_META: Record<string, { label: string; cls: string }> = {
  verified: {
    label: "已核验 verified",
    cls: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  },
  assumed: {
    label: "待确认假设 assumed",
    cls: "border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300",
  },
  uncertain: {
    label: "不确定 uncertain",
    cls: "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300",
  },
  conflict: {
    label: "口径冲突 conflict",
    cls: "border-rose-500/35 bg-rose-500/10 text-rose-700 dark:text-rose-300",
  },
};

const ACTION_STATUS_META: Record<string, { label: string; cls: string }> = {
  pending: { label: "待处理", cls: "border-border bg-muted/40 text-muted-foreground" },
  in_progress: {
    label: "进行中",
    cls: "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300",
  },
  done: {
    label: "已完成",
    cls: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  },
  blocked: {
    label: "受阻",
    cls: "border-rose-500/35 bg-rose-500/10 text-rose-700 dark:text-rose-300",
  },
};

const NEXT_ACTION_STATUS: Record<string, string[]> = {
  pending: ["pending", "in_progress", "done", "blocked"],
  in_progress: ["in_progress", "done", "blocked"],
  blocked: ["blocked", "in_progress", "done"],
  done: ["done"],
};

const REVIEW_ROLES = [
  { key: "planner", label: "计划" },
  { key: "procurement", label: "采购" },
  { key: "quality", label: "质量" },
  { key: "delivery", label: "交付" },
];

function messageOf(err: unknown): string {
  return err instanceof Error && err.message ? err.message : "操作失败，请稍后重试。";
}

function fmtTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return formatDate(iso);
  } catch {
    return iso;
  }
}

function fieldStatusMeta(status: string): { label: string; cls: string } {
  return FIELD_STATUS_META[status] ?? { label: status || "未知", cls: "border-border text-muted-foreground" };
}

function basisText(basis: unknown): string {
  if (basis == null) return "";
  if (typeof basis === "string") return basis;
  if (Array.isArray(basis)) {
    return basis
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const o = item as Record<string, unknown>;
          const msg = o.message ?? o.text ?? o.expression ?? o.label;
          return typeof msg === "string" ? msg : JSON.stringify(o);
        }
        return String(item);
      })
      .filter(Boolean)
      .join("；");
  }
  if (typeof basis === "object") {
    const o = basis as Record<string, unknown>;
    const msg = o.message ?? o.text ?? o.expression ?? o.label;
    return typeof msg === "string" ? msg : JSON.stringify(o);
  }
  return String(basis);
}

function Pill({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10.5px] font-medium leading-4",
        className ?? "border-border text-muted-foreground",
      )}
    >
      {children}
    </span>
  );
}

function ErrorBlock({ message }: { message?: string | null }) {
  if (!message) return null;
  return (
    <p
      role="alert"
      className="mt-3 flex items-start gap-2 rounded-md border border-rose-500/30 bg-rose-500/5 px-3 py-2 text-[12.5px] leading-relaxed text-rose-700 dark:text-rose-300"
    >
      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span className="min-w-0 break-words">{message}</span>
    </p>
  );
}

function Panel({
  step,
  title,
  description,
  children,
  action,
}: {
  step: string;
  title: string;
  description?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <section aria-label={title} className="rounded-xl border border-border bg-card">
      <div className="flex flex-col gap-3 border-b border-border px-5 py-4 sm:flex-row sm:items-start sm:justify-between sm:px-6">
        <div className="min-w-0">
          <p className="editorial-kicker">{step}</p>
          <h2 className="mt-1.5 font-serif text-[20px] font-semibold leading-tight tracking-[-0.01em] sm:text-[22px]">
            {title}
          </h2>
          {description ? (
            <p className="mt-1.5 max-w-3xl text-[12.5px] leading-relaxed text-muted-foreground">{description}</p>
          ) : null}
        </div>
        {action ? <div className="shrink-0">{action}</div> : null}
      </div>
      <div className="px-5 py-5 sm:px-6">{children}</div>
    </section>
  );
}

function Metric({
  label,
  value,
  hint,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <div className="min-w-0 bg-background/50 px-3 py-2.5">
      <p className="text-[10.5px] leading-tight text-muted-foreground">{label}</p>
      <p className="mt-1.5 truncate font-mono text-[17px] leading-none tabular-nums text-foreground">{value}</p>
      {hint ? <p className="mt-1.5 truncate text-[10.5px] text-muted-foreground">{hint}</p> : null}
    </div>
  );
}

function LoadingLine({ text }: { text: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-6 text-[12.5px] text-muted-foreground">
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
      {text}
    </div>
  );
}

function DataSummary({ data }: { data: IndustryScenario | undefined | null }) {
  if (!data) return null;
  const orders = normalizedOrders(data.orders, data.clients);
  const demand = orders.reduce((sum, o) => sum + o.demand, 0);
  const unit = data.unit ?? "";
  const ru = data.ru ?? "";
  const offer = data.offer ?? [];
  const price = data.price ?? [];
  return (
    <div className="mt-3">
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-4 xl:grid-cols-8">
        <Metric label="订单需求" value={demand} hint={`${orders.length} 张订单 · ${unit || "单位"}`} />
        <Metric label="已有成品" value={data.finished ?? "—"} hint={unit} />
        <Metric label="账面资源" value={data.book ?? "—"} hint={ru} />
        <Metric label="已冻结资源" value={data.blocked ?? "—"} hint={ru} />
        <Metric label="在途资源" value={data.incoming ?? "—"} hint={ru} />
        <Metric label="单位资源产出率" value={data.rate ?? "—"} hint={`1 ${ru || "资源"} → ${unit || "产出"}`} />
        <Metric label="产出上限" value={data.cap ?? "—"} hint={unit} />
        <Metric label="演练预算" value={data.budget != null ? `¥${data.budget}` : "—"} hint="元 · 比较时转 budget_fen" />
      </dl>
      <div className="mt-2 grid gap-x-6 gap-y-1 text-[11.5px] leading-relaxed text-muted-foreground sm:grid-cols-2">
        <p>
          <span className="text-foreground">产品 / 资源：</span>
          {data.product ?? "—"}（{unit || "—"}） / {data.resource ?? "—"}（{ru || "—"}）
        </p>
        <p>
          <span className="text-foreground">基准报价 B / C：</span>
          {offer.length >= 2 ? `${offer[0]} / ${offer[1]} ${unit} · 增量单价 ${price[0] ?? "—"} / ${price[1] ?? "—"} 元` : "—"}
        </p>
        {data.change ? (
          <p>
            <span className="text-foreground">变化提示：</span>
            {data.change}
          </p>
        ) : null}
        {data.task ? (
          <p>
            <span className="text-foreground">任务说明：</span>
            {data.task}
          </p>
        ) : null}
        {data.note ? (
          <p className="sm:col-span-2">
            <span className="text-foreground">口径备注：</span>
            {data.note}
          </p>
        ) : null}
      </div>
    </div>
  );
}

function OptionDetail({ option }: { option: IndustryOption }) {
  const allocation = option.allocation ?? [];
  const formulas = option.formulas ?? [];
  return (
    <div className="mt-2 space-y-3 rounded-md border border-border bg-background/60 p-2.5">
      <div>
        <p className="text-[11px] font-medium">订单分配（allocation）</p>
        {allocation.length === 0 ? (
          <p className="mt-1 text-[11px] text-muted-foreground">该方案没有订单分配明细（不交付）。</p>
        ) : (
          <div className="mt-1 overflow-x-auto">
            <table className="w-full min-w-[420px] border-collapse text-left text-[11px]">
              <thead>
                <tr className="text-muted-foreground">
                  <th className="border-b border-border px-1 py-1 font-normal">订单</th>
                  <th className="border-b border-border px-1 py-1 font-normal">客户</th>
                  <th className="border-b border-border px-1 py-1 text-right font-normal">优先级</th>
                  <th className="border-b border-border px-1 py-1 text-right font-normal">需求</th>
                  <th className="border-b border-border px-1 py-1 text-right font-normal">分配</th>
                  <th className="border-b border-border px-1 py-1 text-right font-normal">缺口</th>
                </tr>
              </thead>
              <tbody>
                {allocation.map((row) => (
                  <tr key={row.order_id} className="border-b border-border/50 last:border-0">
                    <td className="px-1 py-1 font-mono text-[10px]">{row.order_id}</td>
                    <td className="px-1 py-1">{row.client ?? "—"}</td>
                    <td className="px-1 py-1 text-right font-mono">{row.priority ?? "—"}</td>
                    <td className="px-1 py-1 text-right font-mono">{row.demand}</td>
                    <td className="px-1 py-1 text-right font-mono">{row.allocated}</td>
                    <td className="px-1 py-1 text-right font-mono">{row.gap}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <div>
        <p className="text-[11px] font-medium">公式（formula）</p>
        {formulas.length === 0 ? (
          <p className="mt-1 text-[11px] text-muted-foreground">该方案没有公式明细。</p>
        ) : (
          <ul className="mt-1 space-y-1.5">
            {formulas.map((fm, i) => (
              <li key={`${fm.label}-${i}`} className="text-[11px] leading-relaxed">
                <span className="font-medium">{fm.label}</span>
                <span className="text-muted-foreground">：{fm.expression} = </span>
                <span className="font-mono">
                  {fm.value} {fm.unit ?? ""}
                </span>
                {(fm.source_ids ?? []).length ? (
                  <span className="ml-1 font-mono text-[10px] text-muted-foreground">
                    来源 {(fm.source_ids ?? []).join(", ")}
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

type PreviewState = { id: string; title: string; content: string };
type OutcomeForm = { decisionId: string; delivery: string; cost: string; reason: string; note: string };

// ─────────────────────────────────────────────────────────────────────────────
// 页面
// ─────────────────────────────────────────────────────────────────────────────

export default function IndustryWorkbenchPage() {
  const { id: projectId } = useParams<{ id: string }>();
  const pid = projectId ?? "";
  const queryClient = useQueryClient();

  // — 选择与表单状态 —
  const [pickedTemplate, setPickedTemplate] = useState<string | null>(null);
  const [selectedDraftId, setSelectedDraftId] = useState<string | null>(null);
  const [assumptionEdit, setAssumptionEdit] = useState<{ key: string; values: Record<string, string> } | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [freezeError, setFreezeError] = useState<string | null>(null);
  const [selectedSnapshotId, setSelectedSnapshotId] = useState<string | null>(null);
  const [budgetEdit, setBudgetEdit] = useState<{ snapshotId: string; value: string } | null>(null);
  const [eventsEdit, setEventsEdit] = useState<{ snapshotId: string; ids: string[] } | null>(null);
  const [stateOverride, setStateOverride] = useState<{ snapshotId: string; stateId: string | null } | null>(null);
  const [selectedComparisonId, setSelectedComparisonId] = useState<string | null>(null);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [expandedOption, setExpandedOption] = useState<{ comparisonId: string; code: string } | null>(null);
  const [adoptTarget, setAdoptTarget] = useState<{ comparisonId: string; code: string } | null>(null);
  const [adoptReason, setAdoptReason] = useState("");
  const [decisionError, setDecisionError] = useState<string | null>(null);
  const [reviewRoles, setReviewRoles] = useState<string[]>(REVIEW_ROLES.map((r) => r.key));
  const [reviewQuestion, setReviewQuestion] = useState("");
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [actionDrafts, setActionDrafts] = useState<Record<string, string>>({});
  const [actionError, setActionError] = useState<string | null>(null);
  const [outcomeForm, setOutcomeForm] = useState<OutcomeForm | null>(null);
  const [outcomeError, setOutcomeError] = useState<string | null>(null);
  const outcomeKeyRef = useRef<{ decisionId: string; key: string } | null>(null);
  const [reportError, setReportError] = useState<string | null>(null);
  const [preview, setPreview] = useState<PreviewState | null>(null);
  const [previewLoadingId, setPreviewLoadingId] = useState<string | null>(null);
  const [downloading, setDownloading] = useState<string | null>(null);

  // — 查询 —
  const overviewQuery = useQuery({
    queryKey: ["industry", pid, "overview"],
    queryFn: () => industryApi.overview(pid),
    enabled: Boolean(pid),
  });
  const projectQuery = useQuery({
    queryKey: ["industry", pid, "project"],
    queryFn: () => api.getProject(pid),
    enabled: Boolean(pid),
    retry: 1,
  });
  const overview = overviewQuery.data;
  const comparisonQuery = useQuery({
    queryKey: ["industry", pid, "comparison", selectedComparisonId],
    queryFn: () => industryApi.getComparison(pid, selectedComparisonId as string),
    enabled: Boolean(pid && selectedComparisonId),
  });

  // — 变更 —
  const createDraftMutation = useMutation({
    mutationFn: (templateCode: string) => industryApi.createDraft(pid, templateCode),
  });
  const patchDraftMutation = useMutation({
    mutationFn: (vars: { draftId: string; patch: IndustryDraftPatch }) =>
      industryApi.patchDraft(pid, vars.draftId, vars.patch),
  });
  const freezeMutation = useMutation({
    mutationFn: (vars: { draftId: string; revision: number; assumptions: IndustryAssumption[] }) =>
      industryApi.freezeDraft(pid, vars.draftId, {
        revision: vars.revision,
        assumptions: vars.assumptions,
        confirm: true,
      }),
  });
  const createComparisonMutation = useMutation({
    mutationFn: (vars: {
      snapshotId: string;
      sourceStateId: string | null;
      budgetFen: number;
      eventIds: string[];
    }) =>
      industryApi.createComparison(
        pid,
        {
          snapshot_id: vars.snapshotId,
          source_state_id: vars.sourceStateId,
          conditions: { budget_fen: vars.budgetFen, event_ids: vars.eventIds },
          option_codes: ["A", "B", "C"],
          objective: ["min_shortfall", "min_incremental_cost"],
          mode: "rules",
        },
        idempotencyKey("compare"),
      ),
  });
  const reviewMutation = useMutation({
    mutationFn: (vars: { comparisonId: string; roles: string[]; question?: string }) =>
      industryApi.createReview(pid, vars.comparisonId, {
        mode: "rules",
        visible_roles: vars.roles,
        question: vars.question,
      }),
  });
  const createDecisionMutation = useMutation({
    mutationFn: (vars: { comparisonId: string; expectedRevision: number; optionCode: string; reason: string }) =>
      industryApi.createDecision(
        pid,
        {
          comparison_id: vars.comparisonId,
          expected_revision: vars.expectedRevision,
          option_code: vars.optionCode,
          reason: vars.reason,
        },
        idempotencyKey("decision"),
      ),
  });
  const patchActionMutation = useMutation({
    mutationFn: (vars: { actionId: string; status: string }) =>
      industryApi.patchAction(pid, vars.actionId, { status: vars.status }),
  });
  const outcomeMutation = useMutation({
    mutationFn: (vars: { decisionId: string; payload: Parameters<typeof industryApi.recordOutcome>[2]; key: string }) =>
      industryApi.recordOutcome(pid, vars.decisionId, vars.payload, vars.key),
  });
  const createReportMutation = useMutation({
    mutationFn: (decisionId: string) => industryApi.createReport(pid, decisionId),
  });

  // — 守卫 —
  if (!pid) {
    return (
      <div className="mx-auto w-full max-w-[1200px] px-5 py-10 sm:px-8">
        <div className="rounded-lg border border-border bg-card p-6">
          <h1 className="font-serif text-[22px] font-semibold">缺少项目编号</h1>
          <p className="mt-2 text-[13px] text-muted-foreground">工业推演工作台需要从项目进入。</p>
          <Button asChild className="mt-4 h-9 rounded-md px-4 text-[12.5px]">
            <Link to="/industry">选择项目</Link>
          </Button>
        </div>
      </div>
    );
  }

  if (overviewQuery.isLoading && !overview) {
    return (
      <div className="mx-auto w-full max-w-[1200px] px-5 py-7 sm:px-8 lg:px-10">
        <div className="rounded-xl border border-border bg-card py-16">
          <LoadingLine text="正在读取工业推演概览（模板、草稿、冻结版本与历史）…" />
        </div>
      </div>
    );
  }

  if (overviewQuery.isError || !overview) {
    return (
      <div className="mx-auto w-full max-w-[1200px] px-5 py-7 sm:px-8 lg:px-10">
        <div className="rounded-xl border border-rose-500/30 bg-card p-6">
          <p className="editorial-kicker">Industry · 工业推演</p>
          <h1 className="mt-2 font-serif text-[24px] font-semibold">工业推演概览加载失败</h1>
          <ErrorBlock message={messageOf(overviewQuery.error)} />
          <div className="mt-4 flex flex-wrap gap-2">
            <Button
              type="button"
              onClick={() => {
                void overviewQuery.refetch();
              }}
              className="h-9 rounded-md px-4 text-[12.5px]"
            >
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              重试
            </Button>
            <Button asChild variant="outline" className="h-9 rounded-md px-3 text-[12.5px]">
              <Link to={`/projects/${pid}`}>
                <ArrowLeft className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                返回项目详情
              </Link>
            </Button>
            <Button asChild variant="outline" className="h-9 rounded-md px-3 text-[12.5px]">
              <Link to="/industry">切换项目</Link>
            </Button>
          </div>
        </div>
      </div>
    );
  }

  // — 以下 overview 已确定存在 —
  const refresh = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["industry", pid, "overview"] }),
      queryClient.invalidateQueries({ queryKey: ["industry", pid, "comparison"] }),
    ]);
  };

  const templates = overview.templates ?? [];
  const template = templates.find((t) => t.code === pickedTemplate) ?? templates[0] ?? null;
  const drafts = [...(overview.drafts ?? [])].sort((a, b) =>
    (b.updated_at ?? "").localeCompare(a.updated_at ?? ""),
  );
  const draft: IndustryDraft | null =
    drafts.find((d) => d.id === selectedDraftId) ?? drafts[0] ?? null;
  const snapshots = [...(overview.snapshots ?? [])].sort(
    (a, b) => b.version - a.version || (b.frozen_at ?? "").localeCompare(a.frozen_at ?? ""),
  );
  const snapshot: IndustrySnapshot | null =
    snapshots.find((s) => s.id === selectedSnapshotId) ?? snapshots[0] ?? null;
  const allComparisons = [...(overview.comparisons ?? [])].sort((a, b) =>
    (b.created_at ?? "").localeCompare(a.created_at ?? ""),
  );
  const activeComparisonId = selectedComparisonId;
  const detail =
    comparisonQuery.data && comparisonQuery.data.id === activeComparisonId
      ? comparisonQuery.data
      : null;
  const decision = detail?.decision ?? null;
  const result = detail?.result;
  const options = result?.options ?? [];
  const unit = result?.basis?.unit ?? snapshot?.data?.unit ?? "";
  const ru = result?.basis?.resource_unit ?? snapshot?.data?.resource ?? "";

  // — 草稿派生值 —
  const draftFields = draft?.field_state?.fields ?? [];
  const assumptionFields = draftFields.filter((f) => f.status === "assumed" || f.status === "uncertain");
  const assumptionKey = draft ? `${draft.id}:${draft.revision}` : "";
  const serverAssumptionMap: Record<string, string> = {};
  for (const a of draft?.assumptions ?? []) {
    const key = typeof a.field === "string" ? a.field : typeof a.label === "string" ? a.label : "";
    if (key) serverAssumptionMap[key] = String(a.note ?? "");
  }
  const assumptionValues: Record<string, string> = {};
  for (const f of assumptionFields) {
    const edited = assumptionEdit && assumptionEdit.key === assumptionKey ? assumptionEdit.values[f.path] : undefined;
    assumptionValues[f.path] = edited ?? serverAssumptionMap[f.path] ?? "";
  }
  const missingAssumptions = assumptionFields.filter((f) => !(assumptionValues[f.path] ?? "").trim());
  const draftIsFrozen = draft?.status === "frozen";
  const draftConflicts = draft?.field_state?.conflicts ?? [];
  const unresolvedConflicts = draftConflicts.filter(
    (c) => c.status !== "resolved" && c.status !== "confirmed",
  );
  const draftIssues = draft?.validation?.issues ?? [];
  const draftSnapshots = snapshots.filter((s) => s.draft_id === draft?.id);
  const draftTemplateSnapshots = draft
    ? snapshots.filter((s) => s.template_code === draft.template_code)
    : [];
  const nextVersion = Math.max(0, ...draftTemplateSnapshots.map((s) => s.version)) + 1;

  // — 快照 / 条件派生值 —
  const rootState = snapshot?.states?.find((s) => s.state_key === "events:[]") ?? null;
  const stateIdForSnapshot =
    stateOverride && stateOverride.snapshotId === snapshot?.id
      ? stateOverride.stateId
      : (rootState?.id ?? null);
  const stateForParent = snapshot?.states?.find((s) => s.id === stateIdForSnapshot) ?? null;
  const parentStateLabel = stateForParent
    ? `${stateForParent.label} · events [${stateForParent.event_ids.join(", ")}]`
    : detail && detail.state_id === stateIdForSnapshot
      ? `${detail.conditions?.state_label ?? "状态"} · events [${(detail.conditions?.event_ids ?? []).join(", ")}]`
      : stateIdForSnapshot
        ? "所选状态"
        : "S0 · events []（起始）";
  const budgetValue =
    budgetEdit && budgetEdit.snapshotId === snapshot?.id
      ? budgetEdit.value
      : String(snapshot?.data?.budget ?? "");
  const budgetNumber = Number(budgetValue);
  const budgetValid = budgetValue.trim() !== "" && Number.isFinite(budgetNumber) && budgetNumber >= 0;
  const budgetFenPreview = budgetValid ? yuanToFen(budgetNumber) : null;
  const activeEventIds =
    eventsEdit && eventsEdit.snapshotId === snapshot?.id ? eventsEdit.ids : [];
  const eventCatalog = snapshot ? scenarioEvents(snapshot.data) : [];
  const unknownActiveEvents = activeEventIds.filter((id) => !eventCatalog.some((ev) => ev.id === id));
  const snapshotForDetail = snapshots.find((s) => s.id === detail?.snapshot_id) ?? snapshot;

  // — 决策 / 结果 / 报告派生值 —
  const decisionInOverview = decision
    ? (overview.decisions ?? []).find((d) => d.id === decision.id)
    : undefined;
  const outcomeSummary: IndustryOutcomeSummary | null =
    decisionInOverview?.outcome_summary ?? decision?.outcome_summary ?? null;
  const chosenOption =
    options.find((o) => o.code === decision?.option_code) ??
    decision?.result?.options?.find((o) => o.code === decision?.option_code) ??
    null;
  const predictedDelivery = outcomeSummary?.predicted?.delivery ?? chosenOption?.delivery ?? null;
  const predictedCostFen = outcomeSummary?.predicted?.cost_fen ?? chosenOption?.cost_fen ?? null;
  const outcomeLatest = outcomeSummary?.latest ?? null;
  const outcomeVariance = outcomeSummary?.variance ?? null;
  const emptyOutcomeDraft: OutcomeForm = {
    decisionId: decision?.id ?? "",
    delivery: "",
    cost: "",
    reason: "",
    note: "",
  };
  const outcomeDraft =
    outcomeForm && decision && outcomeForm.decisionId === decision.id ? outcomeForm : emptyOutcomeDraft;
  const decisionReports = decision
    ? (overview.reports ?? []).filter((r) => r.decision_id === decision.id)
    : [];

  // ── 草稿处理器 ──
  const setAssumptionValue = (path: string, value: string) => {
    setAssumptionEdit({ key: assumptionKey, values: { ...assumptionValues, [path]: value } });
  };

  const handleCreateDraft = async () => {
    if (!template) return;
    try {
      setSaveError(null);
      const created = await createDraftMutation.mutateAsync(template.code);
      setSelectedDraftId(created.id);
      setAssumptionEdit(null);
      setFreezeError(null);
      await refresh();
      toast.success(`已从模板 ${template.code} 创建草稿，请核对字段来源与假设。`);
    } catch (err) {
      setSaveError(messageOf(err));
      toast.error(messageOf(err));
    }
  };

  const handleSaveAssumptions = async () => {
    if (!draft) return;
    setSaveError(null);
    if (missingAssumptions.length > 0) {
      setSaveError("请先为每个假设字段填写“待确认假设”。");
      return;
    }
    try {
      const payload: IndustryAssumption[] = assumptionFields.map((f) => ({
        field: f.path,
        label: f.label,
        note: (assumptionValues[f.path] ?? "").trim(),
      }));
      await patchDraftMutation.mutateAsync({
        draftId: draft.id,
        patch: { revision: draft.revision, assumptions: payload },
      });
      setAssumptionEdit(null);
      await refresh();
      toast.success("假设已保存到草稿（revision 已更新）。");
    } catch (err) {
      setSaveError(messageOf(err));
      await refresh();
    }
  };

  const handleFreeze = async () => {
    if (!draft || draftIsFrozen) return;
    setFreezeError(null);
    if (unresolvedConflicts.length > 0) {
      setFreezeError("仍有未处理的口径冲突，请先确认取舍后再冻结。");
      return;
    }
    if (missingAssumptions.length > 0) {
      setFreezeError("请先为每个假设字段填写“待确认假设”。");
      return;
    }
    if (draft.validation?.valid === false || draftIssues.length > 0) {
      setFreezeError("草稿未通过场景规则校验，不能冻结。请修正后重试。");
      return;
    }
    try {
      let current: IndustryDraft = draft;
      const payload: IndustryAssumption[] = assumptionFields.map((f) => ({
        field: f.path,
        label: f.label,
        note: (assumptionValues[f.path] ?? "").trim(),
      }));
      if (assumptionFields.length > 0) {
        current = await patchDraftMutation.mutateAsync({
          draftId: draft.id,
          patch: { revision: draft.revision, assumptions: payload },
        });
        setAssumptionEdit(null);
      }
      const frozen = await freezeMutation.mutateAsync({
        draftId: current.id,
        revision: current.revision,
        assumptions: payload,
      });
      setSelectedSnapshotId(frozen.snapshot.id);
      setSelectedComparisonId(null);
      setStateOverride({ snapshotId: frozen.snapshot.id, stateId: frozen.state.id });
      setBudgetEdit(null);
      setEventsEdit(null);
      setExpandedOption(null);
      setAdoptTarget(null);
      setAdoptReason("");
      setCompareError(null);
      await refresh();
      toast.success(
        `已冻结为版本 V${frozen.snapshot.version} · ${frozen.state.label}（events: []），可开始条件比较。`,
      );
    } catch (err) {
      setFreezeError(messageOf(err));
      await refresh();
    }
  };

  // ── 快照 / 比较处理器 ──
  const handleSelectSnapshot = (nextId: string) => {
    setSelectedSnapshotId(nextId);
    setSelectedComparisonId(null);
    setExpandedOption(null);
    setAdoptTarget(null);
    setAdoptReason("");
    setDecisionError(null);
    setStateOverride(null);
    setBudgetEdit(null);
    setEventsEdit(null);
    setCompareError(null);
    setActionError(null);
    setOutcomeForm(null);
    setReportError(null);
  };

  const toggleEvent = (eventId: string, checked: boolean) => {
    if (!snapshot) return;
    const next = checked
      ? Array.from(new Set([...activeEventIds, eventId]))
      : activeEventIds.filter((id) => id !== eventId);
    setEventsEdit({ snapshotId: snapshot.id, ids: next });
  };

  const clearEvents = () => {
    if (!snapshot) return;
    setEventsEdit({ snapshotId: snapshot.id, ids: [] });
  };

  const handleCreateComparison = async () => {
    if (!snapshot) return;
    setCompareError(null);
    if (budgetFenPreview == null) {
      setCompareError("请输入不小于 0 的预算（元），最多两位小数。");
      return;
    }
    try {
      const created = await createComparisonMutation.mutateAsync({
        snapshotId: snapshot.id,
        sourceStateId: stateIdForSnapshot,
        budgetFen: budgetFenPreview,
        eventIds: activeEventIds,
      });
      setSelectedComparisonId(created.id);
      setStateOverride({ snapshotId: created.snapshot_id, stateId: created.state_id });
      setEventsEdit({
        snapshotId: created.snapshot_id,
        ids: [...(created.conditions?.event_ids ?? [])],
      });
      setBudgetEdit({
        snapshotId: created.snapshot_id,
        value: fenToYuan(created.conditions?.budget_fen ?? budgetFenPreview),
      });
      setExpandedOption(null);
      setAdoptTarget(null);
      setAdoptReason("");
      setDecisionError(null);
      setActionError(null);
      setOutcomeForm(null);
      setReportError(null);
      await refresh();
      toast.success(
        `已生成比较（状态 ${created.conditions?.state_label ?? "—"}，事件 [${(created.conditions?.event_ids ?? []).join(", ")}]）；规则计算，未调用模型。`,
      );
    } catch (err) {
      setCompareError(messageOf(err));
    }
  };

  const openComparison = (c: IndustryComparison) => {
    setSelectedComparisonId(c.id);
    setSelectedSnapshotId(c.snapshot_id);
    setStateOverride({ snapshotId: c.snapshot_id, stateId: c.state_id });
    setBudgetEdit({ snapshotId: c.snapshot_id, value: fenToYuan(c.conditions?.budget_fen) });
    setEventsEdit({ snapshotId: c.snapshot_id, ids: [...(c.conditions?.event_ids ?? [])] });
    setExpandedOption(null);
    setAdoptTarget(null);
    setAdoptReason("");
    setDecisionError(null);
    setCompareError(null);
    setReviewError(null);
    setActionError(null);
    setOutcomeError(null);
    setReportError(null);
  };

  const toggleOption = (comparisonId: string, code: string) => {
    setExpandedOption((prev) =>
      prev && prev.comparisonId === comparisonId && prev.code === code ? null : { comparisonId, code },
    );
  };

  // ── 复核 / 决策 / 行动处理器 ──
  const toggleReviewRole = (key: string, checked: boolean) => {
    setReviewRoles((prev) =>
      checked ? Array.from(new Set([...prev, key])) : prev.filter((r) => r !== key),
    );
  };

  const handleReview = async () => {
    if (!detail) return;
    setReviewError(null);
    if (reviewRoles.length === 0) {
      setReviewError("请至少选择一个复核角色。");
      return;
    }
    try {
      await reviewMutation.mutateAsync({
        comparisonId: detail.id,
        roles: reviewRoles,
        question: reviewQuestion.trim() || undefined,
      });
      setReviewQuestion("");
      await refresh();
      toast.success("规则复核已完成（规则引擎生成，未调用模型）。");
    } catch (err) {
      setReviewError(messageOf(err));
    }
  };

  const handleAdopt = async (comparisonId: string, code: string) => {
    if (!detail || !adoptReason.trim()) {
      setDecisionError("请填写采纳理由后再确认。");
      return;
    }
    setDecisionError(null);
    try {
      await createDecisionMutation.mutateAsync({
        comparisonId,
        expectedRevision: detail.revision ?? 0,
        optionCode: code,
        reason: adoptReason.trim(),
      });
      setAdoptTarget(null);
      setAdoptReason("");
      setActionDrafts({});
      await refresh();
      toast.success(`已记录人工采纳方案 ${code}（演练回执，不自动下单）。`);
    } catch (err) {
      setDecisionError(messageOf(err));
      await refresh();
    }
  };

  const handleUpdateAction = async (action: IndustryAction, nextStatus: string) => {
    setActionError(null);
    try {
      await patchActionMutation.mutateAsync({ actionId: action.id, status: nextStatus });
      setActionDrafts((prev) => {
        const next = { ...prev };
        delete next[action.id];
        return next;
      });
      await refresh();
      toast.success("行动项状态已更新（演练记录）。");
    } catch (err) {
      setActionError(messageOf(err));
      await refresh();
    }
  };

  // ── 实际结果处理器 ──
  const setOutcomeField = (field: "delivery" | "cost" | "reason" | "note", value: string) => {
    if (!decision) return;
    setOutcomeForm({ ...outcomeDraft, [field]: value, decisionId: decision.id });
  };

  const handleOutcome = async () => {
    if (!decision) return;
    setOutcomeError(null);
    const deliveryText = outcomeDraft.delivery.trim();
    if (!/^\d+$/.test(deliveryText)) {
      setOutcomeError("实际交付必须是不小于 0 的整数。");
      return;
    }
    const actualDelivery = Number(deliveryText);
    let actualCostFen: number | undefined;
    if (outcomeDraft.cost.trim() !== "") {
      const costNumber = Number(outcomeDraft.cost);
      if (!Number.isFinite(costNumber) || costNumber < 0) {
        setOutcomeError("实际增量成本（元）必须是不小于 0 的数字。");
        return;
      }
      actualCostFen = yuanToFen(costNumber);
    }
    try {
      const key =
        outcomeKeyRef.current && outcomeKeyRef.current.decisionId === decision.id
          ? outcomeKeyRef.current.key
          : idempotencyKey("outcome");
      outcomeKeyRef.current = { decisionId: decision.id, key };
      await outcomeMutation.mutateAsync({
        decisionId: decision.id,
        key,
        payload: {
          actual_delivery: actualDelivery,
          ...(actualCostFen != null ? { actual_cost_fen: actualCostFen } : {}),
          reason: outcomeDraft.reason.trim() || undefined,
          note: outcomeDraft.note.trim() || undefined,
        },
      });
      outcomeKeyRef.current = null;
      setOutcomeForm(null);
      await refresh();
      toast.success("已登记实际结果；仅作假设对照，不自动改规则。");
    } catch (err) {
      setOutcomeError(messageOf(err));
    }
  };

  // ── 报告处理器 ──
  const handleCreateReport = async () => {
    if (!decision) return;
    setReportError(null);
    try {
      const created = await createReportMutation.mutateAsync(decision.id);
      setPreview({ id: created.id, title: created.title, content: created.content_markdown });
      await refresh();
      toast.success("已生成规则报告（未调用模型），可预览或下载。");
    } catch (err) {
      setReportError(`生成报告失败：${messageOf(err)}`);
    }
  };

  const handlePreviewReport = async (report: IndustryReportSummary) => {
    setReportError(null);
    setPreviewLoadingId(report.id);
    try {
      const { blob } = await industryApi.downloadReport(pid, report.id, "markdown");
      const content = await blob.text();
      setPreview({ id: report.id, title: report.title, content });
    } catch (err) {
      setReportError(`Markdown 预览失败：${messageOf(err)}`);
      toast.error(messageOf(err));
    } finally {
      setPreviewLoadingId(null);
    }
  };

  const handleDownloadReport = async (
    report: { id: string; title?: string },
    format: "markdown" | "pdf",
  ) => {
    const key = `${report.id}:${format}`;
    setReportError(null);
    setDownloading(key);
    try {
      const { blob, filename } = await industryApi.downloadReport(pid, report.id, format);
      if (format === "pdf" && blob.size === 0) {
        throw new Error("下载得到的 PDF 为空，未保存文件。");
      }
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.rel = "noopener";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 2000);
      toast.success(format === "pdf" ? "PDF 已开始下载。" : "Markdown 已开始下载。");
    } catch (err) {
      const label = format === "pdf" ? "PDF" : "Markdown";
      const msg = `${label} 下载失败：${messageOf(err)}`;
      setReportError(msg);
      toast.error(msg);
    } finally {
      setDownloading(null);
    }
  };

  // ───────────────────────────────────────────────────────────────────────────
  // 渲染
  // ───────────────────────────────────────────────────────────────────────────

  const snapshotMetaLabel = (version: number | undefined, templateCode: string | undefined) =>
    `V${version ?? "?"}${templateCode ? ` · ${templateCode}` : ""}`;

  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 py-6 sm:px-8 sm:py-9 lg:px-10">
      {/* ── 页面头 ───────────────────────────────────────────────────────── */}
      <header className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <p className="editorial-kicker flex flex-wrap items-center gap-2.5">
            <span aria-hidden="true" className="h-px w-6 bg-brand" />
            Industry · 工业推演决策工作台
          </p>
          <h1 className="mt-3 font-serif text-[28px] font-semibold leading-[1.15] tracking-[-0.02em] sm:text-[36px]">
            工业推演 <span className="text-muted-foreground">/</span> 决策工作台
          </h1>
          <p className="mt-2 max-w-2xl text-[13px] leading-relaxed text-muted-foreground">
            项目：
            <span className="text-foreground">{projectQuery.data?.name ?? (projectQuery.isLoading ? "加载中…" : pid)}</span>
            {" · "}草稿 → 冻结 → 三案比较 → 规则复核 → 人工采纳 → 结果对照（演练）
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            asChild
            variant="outline"
            className="h-9 rounded-md border-border bg-card px-3 text-[12.5px] shadow-none"
          >
            <Link to={`/projects/${pid}`}>
              <ArrowLeft className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              返回项目详情
            </Link>
          </Button>
          <Button
            asChild
            variant="outline"
            className="h-9 rounded-md border-border bg-card px-3 text-[12.5px] shadow-none"
          >
            <Link to="/industry">
              <Factory className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              切换项目
            </Link>
          </Button>
        </div>
      </header>

      {/* ── 演练边界声明（必须） ─────────────────────────────────────────── */}
      <section
        aria-label="演练边界声明"
        className="mt-6 rounded-lg border border-amber-500/35 bg-amber-500/[0.06] px-4 py-3.5 sm:px-5"
      >
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" aria-hidden="true" />
          <div className="min-w-0 text-[12.5px] leading-relaxed">
            <p className="font-medium text-foreground">
              规则 / 假设下的演练，不是采购单、调拨单或客户承诺；合成数据仅用于方法验证。
            </p>
            <p className="mt-1 text-muted-foreground">
              所有方案、复核意见、待办与报告均来自已登记输入和确定性规则；
              <strong className="font-medium text-foreground">未调用模型</strong>
              ，不会自动下单或对外承诺。
            </p>
            {overview.notice ? (
              <p className="mt-1 text-muted-foreground">后端声明：{overview.notice}</p>
            ) : null}
          </div>
        </div>
      </section>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Pill
          className={
            overview.capabilities.rules_engine
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
              : "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300"
          }
        >
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          {overview.capabilities.rules_engine ? "规则引擎可用" : "规则引擎不可用"}
        </Pill>
        <Pill
          className={
            overview.capabilities.ai_provider_configured
              ? "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300"
              : "border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300"
          }
        >
          {overview.capabilities.ai_provider_configured
            ? "AI 模型：已配置（本工作台仍只做规则推演）"
            : "AI 模型未配置 · 当前仅规则复核"}
        </Pill>
        <Pill
          className={
            overview.capabilities.pdf_dependency_available
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
              : "border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300"
          }
        >
          PDF 导出：{overview.capabilities.pdf_dependency_available ? "可用" : "依赖未就绪（失败会显示原因）"}
        </Pill>
        <span className="text-[11px] text-muted-foreground">能力以 /overview 返回为准。</span>
      </div>

      <div className="mt-6 space-y-6">
        {/* ── STEP 01 模板与草稿 ─────────────────────────────────────────── */}
        <Panel
          step="STEP 01 · 场景草稿"
          title="选择模板，创建合成场景草稿"
          description="HB-01..HB-04 均为合成数据模板，仅用于方法验证。创建草稿后可核对字段来源、补充假设再冻结；冻结后快照不可改写。"
        >
          <div>
            <h3 className="text-[13px] font-medium">1 · 选择模板</h3>
            {templates.length === 0 ? (
              <p className="mt-2 text-[12.5px] text-muted-foreground">项目还没有可用模板。</p>
            ) : (
              <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                {templates.map((t) => {
                  const active = template?.code === t.code;
                  return (
                    <button
                      key={t.code}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setPickedTemplate(t.code)}
                      className={cn(
                        "flex h-full flex-col rounded-lg border p-3.5 text-left transition-colors",
                        active
                          ? "border-brand bg-brand/5 shadow-[inset_0_0_0_1px_hsl(var(--brand))]"
                          : "border-border bg-background/40 hover:border-brand/40 hover:bg-accent/40",
                      )}
                    >
                      <span className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] tracking-[0.08em] text-brand">{t.code}</span>
                        <span className="font-mono text-[10px] text-muted-foreground">{t.source_count} 条来源</span>
                      </span>
                      <span className="mt-1.5 text-[13px] font-medium leading-snug">{t.title}</span>
                      <span className="mt-1 text-[11.5px] text-muted-foreground">
                        {t.industry} · {t.product}（{t.unit}）
                      </span>
                      <span className="mt-2 text-[11.5px] leading-relaxed text-muted-foreground">
                        事件：{t.event}
                      </span>
                      <span className="mt-2 inline-flex w-fit rounded border border-amber-500/35 bg-amber-500/10 px-1.5 py-0.5 text-[10px] text-amber-800 dark:text-amber-300">
                        合成数据 · 仅用于方法验证
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
            <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
              <Button
                type="button"
                onClick={() => {
                  void handleCreateDraft();
                }}
                disabled={!template || createDraftMutation.isPending}
                className="h-9 w-fit rounded-md px-4 text-[12.5px]"
              >
                {createDraftMutation.isPending ? (
                  <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Plus className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                )}
                用 {template?.code ?? "模板"} 创建草稿
              </Button>
              <span className="text-[11.5px] text-muted-foreground">
                新草稿初始为 revision 1；可反复编辑，冻结后生成不可变版本。
              </span>
            </div>
            <ErrorBlock message={saveError && !draft ? saveError : null} />
          </div>

          {drafts.length > 0 ? (
            <div className="mt-6 border-t border-border pt-5">
              <h3 className="text-[13px] font-medium">2 · 选择草稿</h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {drafts.map((d) => {
                  const active = draft?.id === d.id;
                  const frozenLabel = d.status === "frozen" ? "已冻结" : "草稿";
                  return (
                    <button
                      key={d.id}
                      type="button"
                      aria-pressed={active}
                      onClick={() => {
                        setSelectedDraftId(d.id);
                        setAssumptionEdit(null);
                        setSaveError(null);
                        setFreezeError(null);
                      }}
                      className={cn(
                        "rounded-md border px-3 py-2 text-left text-[12px] transition-colors",
                        active
                          ? "border-brand bg-brand/5 text-foreground"
                          : "border-border bg-background/40 text-muted-foreground hover:bg-accent/40",
                      )}
                    >
                      <span className="block font-medium text-foreground">{d.title}</span>
                      <span className="mt-0.5 block font-mono text-[10px]">
                        {d.template_code} · {frozenLabel} · rev {d.revision}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          ) : null}
        </Panel>

        {/* ── STEP 02 字段来源与假设 / 冻结 ─────────────────────────────── */}
        <Panel
          step="STEP 02 · 字段来源与待确认假设"
          title="核对字段来源，补充假设并冻结"
          description="verified 字段已在来源中核验；assumed / uncertain 字段必须逐条填写“待确认假设”后才能冻结。冻结会生成不可变快照（V1）与起始状态 S0（events: []）。"
        >
          {!draft ? (
            <p className="text-[12.5px] text-muted-foreground">
              尚无草稿。请先在上一步选择模板并创建草稿。
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-[15px] font-medium">{draft.title}</h3>
                <Pill className="border-border text-foreground">{draft.template_code}</Pill>
                <Pill
                  className={
                    draftIsFrozen
                      ? "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300"
                      : "border-border bg-muted/40 text-muted-foreground"
                  }
                >
                  {draftIsFrozen ? "已冻结" : "草稿"}
                </Pill>
                <Pill className="border-border text-muted-foreground">rev {draft.revision}</Pill>
                {draft.synthetic ? (
                  <Pill className="border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300">
                    合成数据 · 仅用于方法验证
                  </Pill>
                ) : null}
              </div>
              <p className="mt-1 break-all font-mono text-[10.5px] text-muted-foreground">
                draft {draft.id} · 更新于 {fmtTime(draft.updated_at)}
              </p>

              <DataSummary data={draft.data} />

              <div className="mt-5">
                <h4 className="text-[12.5px] font-medium">字段来源状态</h4>
                <p className="mt-1 text-[11.5px] leading-relaxed text-muted-foreground">
                  verified = 已核验；assumed = 采用假设值（冻结前必须写明待确认假设）；uncertain = 待确认；conflict = 口径冲突。
                </p>
                {draftFields.length === 0 ? (
                  <p className="mt-2 text-[12px] text-muted-foreground">
                    草稿未提供字段来源状态（field_state 为空）；请先核对后端返回。
                  </p>
                ) : (
                  <ul className="mt-2 divide-y divide-border rounded-md border border-border">
                    {draftFields.map((f) => {
                      const meta = fieldStatusMeta(f.status);
                      const sourceLabels = (f.source_ids ?? []).map((sid) => {
                        const src = (draft.sources ?? []).find((s) => s.id === sid);
                        return src ? `${sid} ${src.label}` : sid;
                      });
                      const editable = f.status === "assumed" || f.status === "uncertain";
                      return (
                        <li key={f.path} className="px-3 py-2.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-[12.5px] font-medium">{f.label}</span>
                            <span className="font-mono text-[10px] text-muted-foreground">{f.path}</span>
                            <Pill className={meta.cls}>{meta.label}</Pill>
                            <span className="ml-auto font-mono text-[10.5px] text-muted-foreground">
                              {sourceLabels.join(" · ") || "无来源编号"}
                            </span>
                          </div>
                          {editable && !draftIsFrozen ? (
                            <div className="mt-2">
                              <label
                                htmlFor={`industry-assumption-${f.path}`}
                                className="text-[11.5px] text-muted-foreground"
                              >
                                待确认假设（必填）
                              </label>
                              <Textarea
                                id={`industry-assumption-${f.path}`}
                                value={assumptionValues[f.path] ?? ""}
                                onChange={(e) => setAssumptionValue(f.path, e.target.value)}
                                placeholder="写明冻结时采用的假设，例如：冻结量与在途均不可动用，按订单优先级顺序分配。"
                                className="mt-1 min-h-[64px] rounded-md bg-background text-[12.5px]"
                              />
                            </div>
                          ) : null}
                          {editable && draftIsFrozen ? (
                            <p className="mt-1 text-[11.5px] leading-relaxed text-muted-foreground">
                              冻结假设：{assumptionValues[f.path] || "（未记录）"}
                            </p>
                          ) : null}
                        </li>
                      );
                    })}
                  </ul>
                )}
                {assumptionFields.length === 0 && draftFields.length > 0 ? (
                  <p className="mt-2 text-[11.5px] text-muted-foreground">
                    当前字段均已核验（verified），无需填写假设，可直接冻结。
                  </p>
                ) : null}
                {!draftIsFrozen && missingAssumptions.length > 0 ? (
                  <p className="mt-2 text-[11.5px] text-amber-700 dark:text-amber-400">
                    还有 {missingAssumptions.length} 个假设字段未填写；填写后可“保存假设 / 冻结”。
                  </p>
                ) : null}
              </div>

              {(draft.sources ?? []).length > 0 ? (
                <details className="mt-3 rounded-md border border-border bg-background/40 px-3 py-2">
                  <summary className="cursor-pointer text-[12px] text-muted-foreground">
                    查看 {(draft.sources ?? []).length} 条来源摘录（用于核对字段依据）
                  </summary>
                  <ul className="mt-2 space-y-2">
                    {(draft.sources ?? []).map((s: IndustrySource) => (
                      <li key={s.id} className="text-[11.5px] leading-relaxed">
                        <span className="font-mono text-[10px] text-brand">{s.id}</span>{" "}
                        <span className="font-medium">{s.label}</span>
                        {s.source_ref ? (
                          <span className="text-muted-foreground"> · {s.source_ref}</span>
                        ) : null}
                        {s.excerpt ? (
                          <p className="mt-0.5 text-muted-foreground">“{s.excerpt}”</p>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </details>
              ) : null}

              {draftConflicts.length > 0 ? (
                <div className="mt-3 rounded-md border border-border bg-background/40 px-3 py-2">
                  <p className="text-[12px] font-medium">口径冲突记录</p>
                  <ul className="mt-1 space-y-1">
                    {draftConflicts.map((c, i) => (
                      <li key={c.id ?? i} className="text-[11.5px] leading-relaxed">
                        <Pill
                          className={
                            c.status === "resolved" || c.status === "confirmed"
                              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                              : "border-rose-500/35 bg-rose-500/10 text-rose-700 dark:text-rose-300"
                          }
                        >
                          {c.status === "resolved" ? "已确认处理" : c.status === "confirmed" ? "已确认" : "待处理"}
                        </Pill>{" "}
                        <span>
                          {c.message ??
                            `${c.field ?? "字段"}：${c.choice ?? ""}${c.choice ? " · " : ""}${c.source ?? ""}`}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {unresolvedConflicts.length > 0 ? (
                <ErrorBlock message="存在未处理的口径冲突，冻结会被后端拒绝。" />
              ) : null}
              {draftIssues.length > 0 || draft.validation?.valid === false ? (
                <ErrorBlock
                  message={`场景校验未通过：${
                    draftIssues
                      .map((it) => [it.path, it.message].filter(Boolean).join("：") || JSON.stringify(it))
                      .join("；") || "请检查草稿字段"
                  }`}
                />
              ) : null}

              {!draftIsFrozen ? (
                <div className="mt-4 flex flex-wrap items-center gap-2">
                  {assumptionFields.length > 0 ? (
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => {
                        void handleSaveAssumptions();
                      }}
                      disabled={
                        patchDraftMutation.isPending ||
                        freezeMutation.isPending ||
                        missingAssumptions.length > 0
                      }
                      className="h-9 rounded-md px-3.5 text-[12.5px]"
                    >
                      {patchDraftMutation.isPending && !freezeMutation.isPending ? (
                        <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Save className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      保存假设（PATCH）
                    </Button>
                  ) : null}
                  <Button
                    type="button"
                    onClick={() => {
                      void handleFreeze();
                    }}
                    disabled={
                      patchDraftMutation.isPending ||
                      freezeMutation.isPending ||
                      missingAssumptions.length > 0 ||
                      unresolvedConflicts.length > 0 ||
                      draftIssues.length > 0 ||
                      draft.validation?.valid === false
                    }
                    className="h-9 rounded-md px-4 text-[12.5px]"
                  >
                    {patchDraftMutation.isPending || freezeMutation.isPending ? (
                      <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Snowflake className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    冻结为 V{nextVersion} / S0
                  </Button>
                  <span className="text-[11.5px] leading-relaxed text-muted-foreground">
                    冻结时先 PATCH 假设（revision 递增），再按新 revision 冻结。实际版本号以服务端返回为准。
                  </span>
                </div>
              ) : (
                <div className="mt-4 rounded-md border border-sky-500/30 bg-sky-500/[0.04] px-3 py-2.5 text-[12px] leading-relaxed">
                  该草稿已冻结：
                  {draftSnapshots.length > 0
                    ? draftSnapshots.map((s) => `V${s.version}`).join("、")
                    : "见下方冻结版本"}
                  。冻结后不可再改写假设；可继续用冻结版本比较。如需改参数，请新建草稿。
                </div>
              )}
              <ErrorBlock message={saveError} />
              <ErrorBlock message={freezeError} />
            </>
          )}
        </Panel>

        {/* ── STEP 03 冻结版本与条件 ─────────────────────────────────────── */}
        <Panel
          step="STEP 03 · 冻结版本与比较条件"
          title="选择冻结版本，设置预算与事件"
          description="预算以“元”填写，提交时换算为 budget_fen（分）。事件通过前端目录勾选；同一事件集合会复用同一规则状态（空事件集合始终回到 S0）。"
        >
          {snapshots.length === 0 || !snapshot ? (
            <p className="text-[12.5px] text-muted-foreground">
              尚无冻结版本。请先在上一步完成草稿冻结（生成 V1 / S0）。
            </p>
          ) : (
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.08fr)]">
              <div>
                <label htmlFor="industry-snapshot" className="text-[12px] font-medium">
                  冻结版本（共 {snapshots.length} 个）
                </label>
                <Select value={snapshot.id} onValueChange={handleSelectSnapshot}>
                  <SelectTrigger
                    id="industry-snapshot"
                    className="mt-1.5 h-10 rounded-md border-border bg-background text-[12.5px]"
                  >
                    <SelectValue placeholder="选择冻结版本" />
                  </SelectTrigger>
                  <SelectContent>
                    {snapshots.map((s) => (
                      <SelectItem key={s.id} value={s.id} className="text-[12.5px]">
                        V{s.version} · {s.template_code} · {fmtTime(s.frozen_at)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>

                <div className="mt-3 rounded-md border border-border bg-background/40 px-3 py-2.5 text-[11.5px] leading-relaxed">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[12.5px] font-medium">
                      {snapshot.data?.title ?? snapshot.template_code}
                    </span>
                    <Pill className="border-brand/40 bg-brand/10 text-foreground">V{snapshot.version}</Pill>
                    <Pill className="border-border text-muted-foreground">{snapshot.template_code}</Pill>
                    {snapshot.synthetic ? (
                      <Pill className="border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300">
                        合成数据
                      </Pill>
                    ) : null}
                  </div>
                  <p className="mt-1 break-all font-mono text-[10.5px] text-muted-foreground">
                    snapshot {snapshot.id}
                  </p>
                  <p className="mt-1 text-muted-foreground">
                    冻结于 {fmtTime(snapshot.frozen_at)} · 规则版本 {snapshot.rules_version ?? "—"} · 已记录假设{" "}
                    {snapshot.assumptions?.length ?? 0} 条 · 来源 {snapshot.sources?.length ?? "—"} 条
                  </p>
                  {(snapshot.states ?? []).length > 0 ? (
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <span className="text-muted-foreground">规则状态：</span>
                      {(snapshot.states ?? []).map((st) => (
                        <Pill
                          key={st.id}
                          className={
                            st.id === stateIdForSnapshot
                              ? "border-brand/40 bg-brand/10 text-foreground"
                              : "border-border text-muted-foreground"
                          }
                        >
                          {st.label} · events [{st.event_ids.join(", ")}]
                        </Pill>
                      ))}
                    </div>
                  ) : null}
                  <details className="mt-2">
                    <summary className="cursor-pointer text-muted-foreground">查看冻结版本关键数据</summary>
                    <DataSummary data={snapshot.data} />
                  </details>
                </div>
              </div>

              <div className="rounded-lg border border-border bg-background/40 p-4">
                <p className="text-[12.5px] font-medium">比较条件（仅规则演练）</p>
                <p className="mt-1 text-[11.5px] leading-relaxed text-muted-foreground">
                  每次比较独立留存，旧比较历史不会被覆盖。相同冻结版本、相同条件可重复比较以留档。
                </p>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <div>
                    <label htmlFor="industry-budget" className="text-[12px] font-medium">
                      演练预算（元）
                    </label>
                    <div className="relative mt-1.5">
                      <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[12px] text-muted-foreground">
                        ¥
                      </span>
                      <Input
                        id="industry-budget"
                        type="number"
                        inputMode="decimal"
                        min={0}
                        step="0.01"
                        value={budgetValue}
                        onChange={(e) => {
                          if (snapshot) setBudgetEdit({ snapshotId: snapshot.id, value: e.target.value });
                        }}
                        placeholder="例如 20000"
                        className="h-9 rounded-md bg-background pl-7 text-[12.5px]"
                      />
                    </div>
                    <p className="mt-1 text-[11px] text-muted-foreground">
                      {budgetFenPreview != null
                        ? `提交 budget_fen = ${budgetFenPreview}（分）`
                        : "请输入不小于 0 的金额；提交时按元四舍五入到分。"}
                    </p>
                  </div>
                  <div>
                    <p className="text-[12px] font-medium">当前父状态</p>
                    <p className="mt-2">
                      <Pill className="border-brand/40 bg-brand/10 text-foreground">{parentStateLabel}</Pill>
                    </p>
                    <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
                      发起比较时以该状态为父状态；提交的事件集合由后端规范化。
                    </p>
                  </div>
                </div>

                <div className="mt-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[12px] font-medium">事件注入</p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={clearEvents}
                      disabled={activeEventIds.length === 0}
                      className="h-7 px-2 text-[11.5px]"
                    >
                      <Eraser className="mr-1 h-3 w-3" aria-hidden="true" />
                      清空事件
                    </Button>
                  </div>
                  {eventCatalog.length === 0 ? (
                    <p className="mt-1.5 text-[11.5px] text-muted-foreground">
                      该冻结版本没有可注入事件，可直接比较基线（事件 []）。
                    </p>
                  ) : (
                    <div className="mt-1.5 space-y-2">
                      {eventCatalog.map((ev) => {
                        const checkboxId = `industry-event-${ev.id}`;
                        const checked = activeEventIds.includes(ev.id);
                        return (
                          <label
                            key={ev.id}
                            htmlFor={checkboxId}
                            className={cn(
                              "flex cursor-pointer items-start gap-2.5 rounded-md border px-3 py-2 text-[12px] transition-colors",
                              checked
                                ? "border-brand/40 bg-brand/5"
                                : "border-border bg-background/40 hover:bg-accent/40",
                            )}
                          >
                            <Checkbox
                              id={checkboxId}
                              checked={checked}
                              onCheckedChange={(value) => toggleEvent(ev.id, value === true)}
                              className="mt-0.5"
                            />
                            <span className="min-w-0">
                              <span className="font-medium">
                                {ev.id} · {ev.title ?? "事件"}
                              </span>
                              <span className="mt-0.5 block text-[11.5px] text-muted-foreground">
                                影响方案 {ev.target ?? "—"} 的可增补量 → {ev.quantity ?? "—"} {unit || "单位"}
                              </span>
                            </span>
                          </label>
                        );
                      })}
                    </div>
                  )}
                  {unknownActiveEvents.length > 0 ? (
                    <p className="mt-1 text-[11px] text-amber-700 dark:text-amber-400">
                      当前条件含不属于该冻结版本的未知事件：{unknownActiveEvents.join("、")}（提交会被后端拒绝）。
                    </p>
                  ) : null}
                  <p className="mt-2 text-[11.5px] leading-relaxed text-muted-foreground">
                    G1 基线：事件 [] → 状态 S0。G2：勾选 E05 → 新状态 S1。再次“清空事件”并比较，事件集合回到
                    []，后端复用同一 S0 规则状态。
                  </p>
                </div>

                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    onClick={() => {
                      void handleCreateComparison();
                    }}
                    disabled={!snapshot || budgetFenPreview == null || createComparisonMutation.isPending}
                    className="h-9 rounded-md px-4 text-[12.5px]"
                  >
                    {createComparisonMutation.isPending ? (
                      <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Play className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    发起 A/B/C 条件比较
                  </Button>
                  <span className="text-[11px] leading-relaxed text-muted-foreground">
                    规则计算 · 不调用模型 · 不生成采购 / 调拨单
                  </span>
                </div>
                <ErrorBlock message={compareError} />
              </div>
            </div>
          )}
        </Panel>

        {/* ── STEP 04 比较历史 ───────────────────────────────────────────── */}
        <Panel
          step="STEP 04 · 比较历史"
          title="每次比较独立留存，旧版本不覆盖"
          description="比较历史保留全部记录（含旧冻结版本与旧预算 / 事件条件）。点击一条记录查看三案、规则复核与决策；旧记录不会被新计算覆盖。"
        >
          {allComparisons.length === 0 ? (
            <p className="text-[12.5px] text-muted-foreground">
              尚无比较记录。请先在上一步设置条件并“发起 A/B/C 条件比较”。
            </p>
          ) : (
            <ul className="space-y-2">
              {allComparisons.map((c) => {
                const snap = snapshots.find((s) => s.id === c.snapshot_id);
                const dec = (overview.decisions ?? []).find((d) => d.comparison_id === c.id);
                const active = activeComparisonId === c.id;
                const events = c.conditions?.event_ids ?? [];
                const rec = c.recommended_code ?? c.result?.recommended ?? null;
                return (
                  <li key={c.id}>
                    <button
                      type="button"
                      aria-pressed={active}
                      onClick={() => openComparison(c)}
                      className={cn(
                        "w-full rounded-md border px-3.5 py-3 text-left transition-colors",
                        active
                          ? "border-brand bg-brand/5"
                          : "border-border bg-background/40 hover:bg-accent/40",
                      )}
                    >
                      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                        <div className="flex flex-wrap items-center gap-2 text-[12px]">
                          <span className="font-mono text-[10.5px] text-muted-foreground">
                            {fmtTime(c.created_at)}
                          </span>
                          <Pill className="border-border text-foreground">
                            {snapshotMetaLabel(snap?.version, snap?.template_code)}
                          </Pill>
                          <Pill className="border-brand/30 bg-brand/5 text-foreground">
                            {c.conditions?.state_label ?? "—"}
                          </Pill>
                          <span className="text-muted-foreground">事件 [{events.join(", ")}]</span>
                          <span className="text-muted-foreground">
                            预算 ¥{fenToYuan(c.conditions?.budget_fen)}
                          </span>
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Pill
                            className={
                              rec
                                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                                : "border-border text-muted-foreground"
                            }
                          >
                            {rec ? `规则推荐 ${rec}` : "无推荐方案"}
                          </Pill>
                          {dec ? (
                            <Pill className="border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300">
                              已采纳 {dec.option_code}（演练）
                            </Pill>
                          ) : null}
                          {active ? (
                            <Pill className="border-brand/40 bg-brand/10 text-brand">当前查看</Pill>
                          ) : null}
                        </div>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Panel>

        {/* ── STEP 05 三案比较 ───────────────────────────────────────────── */}
        <Panel
          step="STEP 05 · 三案比较"
          title="A / B / C 方案规则比较"
          description="三案只在同一冻结版本、同一预算、同一事件状态下比较。交付与缺口按基础单位，增量成本由分换算为元展示。推荐只是规则排序结果，不代表已采纳。"
        >
          {!activeComparisonId ? (
            <p className="text-[12.5px] text-muted-foreground">
              尚无选中的比较记录。请在上一步设置条件并“发起 A/B/C 条件比较”，或在比较历史中打开一条记录。
            </p>
          ) : comparisonQuery.isLoading ? (
            <LoadingLine text="正在读取比较结果…" />
          ) : comparisonQuery.isError ? (
            <div>
              <ErrorBlock message={`比较结果加载失败：${messageOf(comparisonQuery.error)}`} />
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  void comparisonQuery.refetch();
                }}
                className="mt-3 h-8 rounded-md px-3 text-[12px]"
              >
                <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                重试
              </Button>
            </div>
          ) : !detail ? (
            <p className="text-[12.5px] text-muted-foreground">没有可展示的比较数据。</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2 text-[11.5px]">
                <Pill className="border-border text-foreground">
                  {snapshotMetaLabel(snapshotForDetail?.version, snapshotForDetail?.template_code)}
                </Pill>
                <Pill className="border-brand/30 bg-brand/5 text-foreground">
                  状态 {detail.conditions?.state_label ?? "—"} · 事件 [
                  {(detail.conditions?.event_ids ?? []).join(", ")}]
                </Pill>
                <Pill className="border-border text-muted-foreground">
                  预算 ¥{fenToYuan(detail.conditions?.budget_fen)}（{detail.conditions?.budget_fen ?? "—"} 分）
                </Pill>
                <Pill className="border-border text-muted-foreground">
                  规则版本 {detail.rules_version ?? "—"}
                </Pill>
                <Pill className="border-border text-muted-foreground">revision {detail.revision ?? 0}</Pill>
                <span className="text-muted-foreground">比较于 {fmtTime(detail.created_at)}</span>
              </div>

              <div className="mt-3 rounded-md border border-brand/30 bg-brand/5 px-3.5 py-3 text-[12.5px] leading-relaxed">
                <p className="font-medium">
                  {detail.recommended_code ?? result?.recommended
                    ? `规则推荐：方案 ${detail.recommended_code ?? result?.recommended}`
                    : "本次条件下没有可推荐方案"}
                </p>
                {result?.recommendation_reason ? (
                  <p className="mt-1 text-muted-foreground">{result.recommendation_reason}</p>
                ) : null}
                <p className="mt-1 text-[11.5px] text-muted-foreground">
                  推荐仅为规则排序结果，不等于采纳、采购或对外承诺；“可采纳”只说明通过规则硬约束。
                </p>
              </div>

              {result?.basis ? (
                <div className="mt-4">
                  <h4 className="text-[12px] font-medium">计算依据（同一条件，三案共用）</h4>
                  <dl className="mt-2 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-4 xl:grid-cols-8">
                    <Metric label="订单需求" value={result.basis.demand ?? "—"} hint={unit} />
                    <Metric label="已有成品" value={result.basis.finished ?? "—"} hint={unit} />
                    <Metric label="账面资源" value={result.basis.book ?? "—"} hint={ru} />
                    <Metric label="冻结资源" value={result.basis.blocked ?? "—"} hint={ru} />
                    <Metric label="在途资源" value={result.basis.incoming ?? "—"} hint={ru} />
                    <Metric label="净可用资源" value={result.basis.net_resource ?? "—"} hint={`账面 − 冻结 · ${ru}`} />
                    <Metric label="基础可用资源" value={result.basis.base_resource ?? "—"} hint={`净可用 + 在途 · ${ru}`} />
                    <Metric label="产出上限" value={result.basis.capacity ?? "—"} hint={unit} />
                  </dl>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-muted-foreground">
                    单位资源产出率 {result.basis.rate ?? "—"}（每 1 {ru || "资源"} → {unit || "产出"}） · 产品{" "}
                    {result.basis.unit ?? "—"} · 资源 {result.basis.resource_unit ?? "—"}
                  </p>
                  {(result.assumptions ?? []).length > 0 ? (
                    <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
                      计算口径：{(result.assumptions ?? []).join("；")}
                    </p>
                  ) : null}
                </div>
              ) : null}

              {(result?.applied_events ?? []).length > 0 ? (
                <div className="mt-3 rounded-md border border-border bg-background/40 px-3 py-2 text-[11.5px] leading-relaxed">
                  <span className="font-medium">本次生效事件：</span>
                  {(result?.applied_events ?? [])
                    .map((ev) => `${ev.id}${ev.title ? ` ${ev.title}` : ""}（${ev.target ?? "—"} → ${ev.quantity ?? "—"}）`)
                    .join("；")}
                </div>
              ) : null}
              {(result?.exclusion_groups ?? []).length > 0 ? (
                <div className="mt-2 rounded-md border border-border bg-background/40 px-3 py-2 text-[11.5px] leading-relaxed">
                  <span className="font-medium">互斥约束：</span>
                  {(result?.exclusion_groups ?? [])
                    .map((g) => `${g.code ?? ""} ${(g.option_codes ?? []).join(" / ")} · ${g.rule ?? ""}`)
                    .join("；")}
                </div>
              ) : null}

              {options.length === 0 ? (
                <p className="mt-4 text-[12.5px] text-muted-foreground">后端未返回方案明细。</p>
              ) : (
                <div className="mt-4 grid gap-3 lg:grid-cols-3">
                  {options.map((opt) => {
                    const chosen = decision?.option_code === opt.code;
                    const expanded =
                      expandedOption?.comparisonId === detail.id && expandedOption.code === opt.code;
                    const adoptOpen =
                      adoptTarget?.comparisonId === detail.id && adoptTarget.code === opt.code;
                    return (
                      <article
                        key={opt.code}
                        className={cn(
                          "flex flex-col rounded-lg border p-4",
                          chosen
                            ? "border-emerald-500/50 bg-emerald-500/[0.04]"
                            : opt.recommended
                              ? "border-brand/50 bg-background/40"
                              : "border-border bg-background/40",
                        )}
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-[11px] tracking-[0.12em] text-muted-foreground">方案</span>
                          <span className="font-serif text-[26px] font-semibold leading-none">{opt.code}</span>
                          {opt.recommended ? (
                            <Pill className="border-brand/40 bg-brand/10 text-brand">
                              <Sparkles className="h-3 w-3" aria-hidden="true" />
                              规则推荐
                            </Pill>
                          ) : null}
                          {chosen ? (
                            <Pill className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                              已采纳（演练）
                            </Pill>
                          ) : null}
                          <Pill
                            className={
                              opt.eligible
                                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                                : "border-rose-500/35 bg-rose-500/10 text-rose-700 dark:text-rose-300"
                            }
                          >
                            {opt.eligible ? "可采纳 eligible" : "不可采纳 ineligible"}
                          </Pill>
                          {opt.rank != null ? (
                            <span className="ml-auto font-mono text-[10.5px] text-muted-foreground">
                              #{opt.rank}
                            </span>
                          ) : null}
                        </div>
                        <h4 className="mt-2 text-[13px] font-medium">{opt.title ?? "方案"}</h4>
                        {opt.blocked_by_budget ? (
                          <Pill className="mt-1.5 w-fit border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300">
                            超出预算
                          </Pill>
                        ) : null}

                        <dl className="mt-3 grid grid-cols-3 gap-px overflow-hidden rounded-md border border-border bg-border">
                          <div className="min-w-0 bg-card px-2 py-2">
                            <dt className="text-[10px] leading-tight text-muted-foreground">到期可交付</dt>
                            <dd className="mt-1.5 font-mono text-[18px] leading-none">
                              {opt.delivery}
                              <span className="ml-0.5 text-[10px] text-muted-foreground">{unit}</span>
                            </dd>
                          </div>
                          <div className="min-w-0 bg-card px-2 py-2">
                            <dt className="text-[10px] leading-tight text-muted-foreground">缺口</dt>
                            <dd
                              className={cn(
                                "mt-1.5 font-mono text-[18px] leading-none",
                                opt.gap > 0
                                  ? "text-rose-700 dark:text-rose-300"
                                  : "text-emerald-700 dark:text-emerald-300",
                              )}
                            >
                              {opt.gap}
                              <span className="ml-0.5 text-[10px] text-muted-foreground">{unit}</span>
                            </dd>
                          </div>
                          <div className="min-w-0 bg-card px-2 py-2">
                            <dt className="text-[10px] leading-tight text-muted-foreground">增量成本</dt>
                            <dd className="mt-1.5 font-mono text-[15px] leading-none">
                              ¥{fenToYuan(opt.cost_fen)}
                            </dd>
                            <dd className="mt-1 font-mono text-[9.5px] text-muted-foreground">{opt.cost_fen} 分</dd>
                          </div>
                        </dl>
                        <p className="mt-1.5 text-[10.5px] leading-relaxed text-muted-foreground">
                          增量 {opt.incremental_quantity ?? "—"} {opt.incremental_unit ?? unit} · 单价 ¥
                          {opt.unit_price_yuan ?? "—"} · 新增产出 {opt.new_output ?? "—"} {unit}
                          {opt.fulfillment_rate != null
                            ? ` · 满足率 ${Math.round(opt.fulfillment_rate * 100)}%`
                            : ""}
                        </p>

                        {(opt.reasons ?? []).length > 0 ? (
                          <ul className="mt-2 space-y-1 text-[11.5px] leading-relaxed">
                            {(opt.reasons ?? []).map((r, i) => (
                              <li
                                key={`${r.code ?? "reason"}-${i}`}
                                className={cn(
                                  "flex gap-1.5",
                                  opt.eligible
                                    ? "text-muted-foreground"
                                    : "text-rose-700 dark:text-rose-300",
                                )}
                              >
                                <span aria-hidden="true">·</span>
                                <span>
                                  {r.code ? <span className="font-mono text-[10px]">{r.code} </span> : null}
                                  {r.message ?? JSON.stringify(r)}
                                </span>
                              </li>
                            ))}
                          </ul>
                        ) : null}

                        <button
                          type="button"
                          aria-expanded={expanded}
                          onClick={() => toggleOption(detail.id, opt.code)}
                          className="mt-3 inline-flex w-fit items-center gap-1 text-[11.5px] text-brand hover:underline"
                        >
                          {expanded ? (
                            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : (
                            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                          {expanded ? "收起 allocation / 公式" : "查看 allocation / 公式"}
                        </button>
                        {expanded ? <OptionDetail option={opt} /> : null}

                        <div className="mt-3 border-t border-border/70 pt-3">
                          {chosen ? (
                            <p className="text-[11.5px] leading-relaxed text-emerald-700 dark:text-emerald-300">
                              已在决策回执中采纳方案 {opt.code}（人工 · 演练）。
                            </p>
                          ) : decision ? (
                            <p className="text-[11.5px] leading-relaxed text-muted-foreground">
                              该比较已形成决策（方案 {decision.option_code}），不可重复采纳。
                            </p>
                          ) : opt.eligible ? (
                            adoptOpen ? (
                              <div>
                                <label
                                  htmlFor={`industry-adopt-reason-${opt.code}`}
                                  className="text-[11.5px] font-medium"
                                >
                                  采纳理由（必填，写入决策记录）
                                </label>
                                <Textarea
                                  id={`industry-adopt-reason-${opt.code}`}
                                  value={adoptReason}
                                  onChange={(e) => setAdoptReason(e.target.value)}
                                  placeholder="说明为什么采纳该 eligible 方案（仅演练用途）…"
                                  className="mt-1 min-h-[64px] rounded-md bg-background text-[12px]"
                                />
                                <ErrorBlock message={decisionError} />
                                <div className="mt-2 flex flex-wrap gap-2">
                                  <Button
                                    type="button"
                                    size="sm"
                                    onClick={() => {
                                      void handleAdopt(detail.id, opt.code);
                                    }}
                                    disabled={createDecisionMutation.isPending || !adoptReason.trim()}
                                    className="h-8 rounded-md px-3 text-[12px]"
                                  >
                                    {createDecisionMutation.isPending ? (
                                      <Loader2
                                        className="mr-1.5 h-3.5 w-3.5 animate-spin"
                                        aria-hidden="true"
                                      />
                                    ) : (
                                      <ClipboardCheck className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                                    )}
                                    确认采纳（演练回执）
                                  </Button>
                                  <Button
                                    type="button"
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => {
                                      setAdoptTarget(null);
                                      setDecisionError(null);
                                    }}
                                    className="h-8 px-2 text-[12px]"
                                  >
                                    取消
                                  </Button>
                                </div>
                                <p className="mt-1.5 text-[10.5px] leading-relaxed text-muted-foreground">
                                  只生成演练决策与人工待办，不会自动下单或对外承诺。
                                </p>
                              </div>
                            ) : (
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => {
                                  setAdoptTarget({ comparisonId: detail.id, code: opt.code });
                                  setAdoptReason("");
                                  setDecisionError(null);
                                }}
                                className="h-8 rounded-md px-3 text-[12px]"
                              >
                                采纳方案 {opt.code}（填理由）
                              </Button>
                            )
                          ) : (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled
                              title={(opt.reasons ?? []).map((r) => r.message).filter(Boolean).join("；") || "不满足规则约束"}
                              className="h-8 rounded-md px-3 text-[12px]"
                            >
                              不可采纳（规则判定）
                            </Button>
                          )}
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </Panel>

        {/* ── STEP 06 规则复核 ───────────────────────────────────────────── */}
        <Panel
          step="STEP 06 · 规则复核"
          title="规则复核（不调用模型）"
          description="本工作台当前固定以 rules 提交复核；后端提供可选 AI 复核扩展，但本页面尚未接入。确定性规则结果不依赖模型，报告不包含模型生成内容。"
        >
          {!detail ? (
            <p className="text-[12.5px] text-muted-foreground">
              请先选择或生成一条比较记录，再运行规则复核。
            </p>
          ) : (
            <>
              <div className="rounded-md border border-border bg-background/40 p-3.5">
                <p className="text-[12.5px] font-medium">复核范围</p>
                <div className="mt-2 flex flex-wrap gap-x-5 gap-y-2">
                  {REVIEW_ROLES.map((role) => {
                    const id = `industry-review-role-${role.key}`;
                    return (
                      <label
                        key={role.key}
                        htmlFor={id}
                        className="flex cursor-pointer items-center gap-2 text-[12.5px]"
                      >
                        <Checkbox
                          id={id}
                          checked={reviewRoles.includes(role.key)}
                          onCheckedChange={(value) => toggleReviewRole(role.key, value === true)}
                        />
                        {role.label}
                      </label>
                    );
                  })}
                </div>
                <label htmlFor="industry-review-question" className="mt-3 block text-[12px] font-medium">
                  可选：给规则复核的核对问题
                </label>
                <Textarea
                  id="industry-review-question"
                  value={reviewQuestion}
                  onChange={(e) => setReviewQuestion(e.target.value)}
                  placeholder="例如：请核对在途资源与冻结量口径，以及预算约束下各方案缺口。"
                  className="mt-1 min-h-[56px] rounded-md bg-background text-[12.5px]"
                />
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    onClick={() => {
                      void handleReview();
                    }}
                    disabled={reviewMutation.isPending || reviewRoles.length === 0 || !detail}
                    className="h-9 rounded-md px-4 text-[12.5px]"
                  >
                    {reviewMutation.isPending ? (
                      <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <ShieldCheck className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    运行规则复核
                  </Button>
                  <span className="text-[11px] leading-relaxed text-muted-foreground">
                    未调用模型 · 记录复核 notice 与 proposals，不改写比较结果，也不代表真人审批。
                  </span>
                </div>
                <ErrorBlock message={reviewError} />
              </div>

              <h4 className="mt-4 text-[12px] font-medium">
                复核记录（{(detail.reviews ?? []).length}）
              </h4>
              {(detail.reviews ?? []).length === 0 ? (
                <p className="mt-2 text-[12px] text-muted-foreground">尚未运行规则复核。</p>
              ) : (
                <ul className="mt-2 space-y-3">
                  {(detail.reviews ?? []).map((review) => (
                    <li key={review.id} className="rounded-md border border-border bg-background/40 p-3.5">
                      <div className="flex flex-wrap items-center gap-2 text-[11.5px]">
                        <Pill
                          className={
                            review.mode === "rules"
                              ? "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-300"
                              : "border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300"
                          }
                        >
                          {review.mode === "rules" ? "规则复核 mode=rules" : `复核 mode=${review.mode}`}
                        </Pill>
                        <Pill className="border-border text-muted-foreground">{review.status ?? "—"}</Pill>
                        {review.usage?.provider_called === false ? (
                          <Pill className="border-border bg-muted/40 text-muted-foreground">
                            未调用模型 · provider_called=false
                          </Pill>
                        ) : (
                          <Pill className="border-border text-muted-foreground">
                            model_name: {review.model_name ?? "未记录"}
                          </Pill>
                        )}
                        <span className="ml-auto font-mono text-[10px] text-muted-foreground">
                          {fmtTime(review.created_at)}
                        </span>
                      </div>
                      {review.notice ? (
                        <div className="mt-2 rounded-md border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-[11.5px] leading-relaxed text-amber-800 dark:text-amber-300">
                          <span className="font-medium">notice：</span>
                          {review.notice}
                        </div>
                      ) : null}
                      {review.mode === "rules" ? (
                        <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
                          该次复核为规则复核：来自已登记计算与输入，不调用模型，不代表真人审批。
                        </p>
                      ) : null}
                      {(review.proposals ?? []).length === 0 ? (
                        <p className="mt-2 text-[11.5px] text-muted-foreground">本次复核没有 proposals。</p>
                      ) : (
                        <ul className="mt-2 space-y-2">
                          {(review.proposals ?? []).map((p, i) => (
                            <li
                              key={`${review.id}-${i}`}
                              className="rounded-md border border-border/70 bg-card px-3 py-2 text-[12px] leading-relaxed"
                            >
                              <div className="flex flex-wrap items-center gap-1.5">
                                <Pill className="border-border text-foreground">{p.role}</Pill>
                                {p.stance ? (
                                  <Pill className="border-border text-muted-foreground">{p.stance}</Pill>
                                ) : null}
                              </div>
                              {p.question ? <p className="mt-1 font-medium">{p.question}</p> : null}
                              {p.text ? (
                                <p className="mt-1 whitespace-pre-wrap text-muted-foreground">{p.text}</p>
                              ) : null}
                              {basisText(p.basis) ? (
                                <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
                                  依据：{basisText(p.basis)}
                                </p>
                              ) : null}
                              {(p.source_ids ?? []).length > 0 ? (
                                <p className="mt-1 font-mono text-[10px] text-muted-foreground">
                                  来源：{(p.source_ids ?? []).join(", ")}
                                </p>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
        </Panel>

        {/* ── STEP 07 决策与行动 ─────────────────────────────────────────── */}
        <Panel
          step="STEP 07 · 决策与行动项"
          title="人工采纳（演练回执）与行动清单"
          description="只有 eligible 方案可以采纳；ineligible 方案前端禁用且后端也会拒绝。采纳仅记录人工决策与行动项，不自动下单、不调拨、不构成客户承诺。"
        >
          {!detail ? (
            <p className="text-[12.5px] text-muted-foreground">
              请先选择或生成一条比较记录。
            </p>
          ) : !decision ? (
            <p className="rounded-md border border-dashed border-border px-4 py-5 text-[12.5px] leading-relaxed text-muted-foreground">
              尚未形成决策。请在上方三案中选择 eligible 方案并填写理由，确认后会生成演练决策回执与人工行动清单。
            </p>
          ) : (
            <>
              <div className="rounded-lg border border-emerald-500/35 bg-emerald-500/[0.04] p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <Pill className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                    演练决策回执 · {decision.status ?? "confirmed"}
                  </Pill>
                  <span className="text-[15px] font-medium">采纳方案 {decision.option_code}</span>
                  {decision.recommended_code ? (
                    <span className="text-[11.5px] text-muted-foreground">
                      规则推荐 {decision.recommended_code}
                    </span>
                  ) : null}
                  <span className="ml-auto font-mono text-[10px] text-muted-foreground">
                    {fmtTime(decision.created_at)}
                  </span>
                </div>
                <dl className="mt-3 grid gap-x-6 gap-y-2 text-[12px] sm:grid-cols-2">
                  <div>
                    <dt className="text-muted-foreground">采纳理由</dt>
                    <dd className="mt-0.5 whitespace-pre-wrap">{decision.reason || "（未填写）"}</dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">操作人 / 决策编号</dt>
                    <dd className="mt-0.5 break-all font-mono text-[11px]">
                      {decision.operator ?? decision.created_by ?? "—"} · {decision.id}
                    </dd>
                  </div>
                </dl>
                <p className="mt-3 text-[11.5px] leading-relaxed text-amber-800 dark:text-amber-300">
                  本回执仅表示人工采纳记录（演练）。不是采购单、调拨单或客户承诺，也不向任何外部系统下发指令。
                </p>
              </div>

              <h4 className="mt-4 text-[12px] font-medium">
                人工行动项（{decision.actions?.length ?? 0}）
              </h4>
              {(decision.actions ?? []).length === 0 ? (
                <p className="mt-2 text-[12px] text-muted-foreground">没有生成行动项。</p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {(decision.actions ?? []).map((action) => {
                    const statusMeta = ACTION_STATUS_META[action.status] ?? {
                      label: action.status,
                      cls: "border-border text-muted-foreground",
                    };
                    const currentStatus = actionDrafts[action.id] ?? action.status;
                    const allowed = NEXT_ACTION_STATUS[action.status] ?? [
                      action.status,
                      "in_progress",
                      "blocked",
                      "pending",
                    ];
                    const statusOptions = Array.from(new Set([action.status, ...allowed]));
                    const deps = action.dependencies ?? [];
                    const missingDeps = deps.filter(
                      (kind) =>
                        !(decision.actions ?? []).some((a) => a.kind === kind && a.status === "done"),
                    );
                    const busy = patchActionMutation.isPending && patchActionMutation.variables?.actionId === action.id;
                    const note =
                      action.detail && typeof action.detail.note === "string" ? action.detail.note : null;
                    return (
                      <li key={action.id} className="rounded-md border border-border bg-background/40 p-3.5">
                        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="text-[12.5px] font-medium">{action.title}</span>
                              {action.kind ? (
                                <Pill className="border-border font-mono text-muted-foreground">
                                  {action.kind}
                                </Pill>
                              ) : null}
                              <Pill className={statusMeta.cls}>{statusMeta.label}</Pill>
                            </div>
                            {note ? (
                              <p className="mt-1 whitespace-pre-wrap text-[11.5px] leading-relaxed text-muted-foreground">
                                {note}
                              </p>
                            ) : null}
                            <p className="mt-1.5 text-[11px] text-muted-foreground">
                              负责人：{action.owner || "未指定"}
                              {action.due_at ? ` · 截止 ${fmtTime(action.due_at)}` : " · 无截止时间"}
                            </p>
                            {deps.length > 0 ? (
                              <p className="mt-1 text-[11px] text-muted-foreground">
                                前置依赖：{deps.join("、")}
                                {missingDeps.length > 0
                                  ? `（未完成：${missingDeps.join("、")}）`
                                  : "（已满足）"}
                              </p>
                            ) : null}
                          </div>
                          <div className="flex shrink-0 flex-wrap items-center gap-2">
                            <label className="sr-only" htmlFor={`industry-action-status-${action.id}`}>
                              行动项状态
                            </label>
                            <select
                              id={`industry-action-status-${action.id}`}
                              value={currentStatus}
                              onChange={(e) =>
                                setActionDrafts((prev) => ({ ...prev, [action.id]: e.target.value }))
                              }
                              className="h-8 rounded-md border border-border bg-background px-2 text-[11.5px]"
                            >
                              {statusOptions.map((st) => (
                                <option
                                  key={st}
                                  value={st}
                                  disabled={st === "done" && missingDeps.length > 0}
                                >
                                  {ACTION_STATUS_META[st]?.label ?? st}
                                </option>
                              ))}
                            </select>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                void handleUpdateAction(action, currentStatus);
                              }}
                              disabled={
                                busy ||
                                currentStatus === action.status ||
                                (currentStatus === "done" && missingDeps.length > 0)
                              }
                              className="h-8 rounded-md px-2.5 text-[11.5px]"
                            >
                              {busy ? (
                                <Loader2 className="mr-1 h-3 w-3 animate-spin" aria-hidden="true" />
                              ) : (
                                <RefreshCw className="mr-1 h-3 w-3" aria-hidden="true" />
                              )}
                              更新状态
                            </Button>
                          </div>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
              <ErrorBlock message={actionError} />
            </>
          )}
        </Panel>

        {/* ── STEP 08 实际结果 ───────────────────────────────────────────── */}
        <Panel
          step="STEP 08 · 实际结果对照"
          title="登记实际结果，对照预测与偏差"
          description="实际结果仅用于假设对照：不会因一次结果自动改写规则、推荐或历史比较（不自动改规则）。"
        >
          {!detail || !decision ? (
            <p className="text-[12.5px] text-muted-foreground">
              先形成人工采纳决策后，才能登记实际结果并与该方案的预测值对照。
            </p>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-md border border-border bg-background/40 p-3.5">
                  <p className="text-[11px] text-muted-foreground">
                    交付（{unit || "单位"}） · 预测 vs 最新实际
                  </p>
                  <div className="mt-2 grid grid-cols-3 gap-2">
                    <div>
                      <p className="text-[10.5px] text-muted-foreground">预测</p>
                      <p className="mt-0.5 font-mono text-[20px] leading-none">
                        {predictedDelivery ?? "—"}
                      </p>
                    </div>
                    <div>
                      <p className="text-[10.5px] text-muted-foreground">最新实际</p>
                      <p className="mt-0.5 font-mono text-[20px] leading-none">
                        {outcomeLatest ? outcomeLatest.actual_delivery : "—"}
                      </p>
                    </div>
                    <div>
                      <p className="text-[10.5px] text-muted-foreground">偏差（实际 − 预测）</p>
                      <p
                        className={cn(
                          "mt-0.5 font-mono text-[20px] leading-none",
                          outcomeVariance?.delivery == null
                            ? "text-muted-foreground"
                            : outcomeVariance.delivery > 0
                              ? "text-emerald-700 dark:text-emerald-300"
                              : outcomeVariance.delivery < 0
                                ? "text-rose-700 dark:text-rose-300"
                                : "text-foreground",
                        )}
                      >
                        {outcomeVariance?.delivery != null
                          ? `${outcomeVariance.delivery > 0 ? "+" : ""}${outcomeVariance.delivery}`
                          : "—"}
                      </p>
                    </div>
                  </div>
                </div>
                <div className="rounded-md border border-border bg-background/40 p-3.5">
                  <p className="text-[11px] text-muted-foreground">
                    增量成本（元） · 预测 vs 最新实际
                  </p>
                  <div className="mt-2 grid grid-cols-3 gap-2">
                    <div>
                      <p className="text-[10.5px] text-muted-foreground">预测</p>
                      <p className="mt-0.5 font-mono text-[18px] leading-none">
                        {predictedCostFen != null ? `¥${fenToYuan(predictedCostFen)}` : "—"}
                      </p>
                    </div>
                    <div>
                      <p className="text-[10.5px] text-muted-foreground">最新实际</p>
                      <p className="mt-0.5 font-mono text-[18px] leading-none">
                        {outcomeLatest?.actual_cost_fen != null
                          ? `¥${fenToYuan(outcomeLatest.actual_cost_fen)}`
                          : "—"}
                      </p>
                    </div>
                    <div>
                      <p className="text-[10.5px] text-muted-foreground">偏差（实际 − 预测）</p>
                      <p
                        className={cn(
                          "mt-0.5 font-mono text-[18px] leading-none",
                          outcomeVariance?.cost_fen == null
                            ? "text-muted-foreground"
                            : outcomeVariance.cost_fen > 0
                              ? "text-rose-700 dark:text-rose-300"
                              : outcomeVariance.cost_fen < 0
                                ? "text-emerald-700 dark:text-emerald-300"
                                : "text-foreground",
                        )}
                      >
                        {outcomeVariance?.cost_fen != null
                          ? `${outcomeVariance.cost_fen > 0 ? "+" : outcomeVariance.cost_fen < 0 ? "−" : ""}¥${fenToYuan(
                              Math.abs(outcomeVariance.cost_fen),
                            )}`
                          : "—"}
                      </p>
                    </div>
                  </div>
                </div>
              </div>
              {!outcomeLatest ? (
                <p className="mt-2 text-[11.5px] text-muted-foreground">
                  尚未登记实际结果；以上“最新实际”为空。登记后展示 prediction vs actual 的偏差。
                </p>
              ) : null}

              <div className="mt-4 rounded-md border border-border bg-background/40 p-3.5">
                <p className="text-[12.5px] font-medium">登记实际结果（人工录入）</p>
                <div className="mt-2 grid gap-3 sm:grid-cols-2">
                  <div>
                    <label htmlFor="industry-outcome-delivery" className="text-[11.5px] font-medium">
                      实际交付（{unit || "单位"}，整数，必填）
                    </label>
                    <Input
                      id="industry-outcome-delivery"
                      type="number"
                      inputMode="numeric"
                      min={0}
                      step={1}
                      value={outcomeDraft.delivery}
                      onChange={(e) => setOutcomeField("delivery", e.target.value)}
                      placeholder="例如 760"
                      className="mt-1 h-9 rounded-md bg-background text-[12.5px]"
                    />
                  </div>
                  <div>
                    <label htmlFor="industry-outcome-cost" className="text-[11.5px] font-medium">
                      实际增量成本（元，可选）
                    </label>
                    <Input
                      id="industry-outcome-cost"
                      type="number"
                      inputMode="decimal"
                      min={0}
                      step="0.01"
                      value={outcomeDraft.cost}
                      onChange={(e) => setOutcomeField("cost", e.target.value)}
                      placeholder="例如 12000"
                      className="mt-1 h-9 rounded-md bg-background text-[12.5px]"
                    />
                  </div>
                  <div>
                    <label htmlFor="industry-outcome-reason" className="text-[11.5px] font-medium">
                      原因 / 差异说明（可选）
                    </label>
                    <Input
                      id="industry-outcome-reason"
                      value={outcomeDraft.reason}
                      onChange={(e) => setOutcomeField("reason", e.target.value)}
                      placeholder="例如：到货晚于假设"
                      className="mt-1 h-9 rounded-md bg-background text-[12.5px]"
                    />
                  </div>
                  <div>
                    <label htmlFor="industry-outcome-note" className="text-[11.5px] font-medium">
                      备注（可选）
                    </label>
                    <Input
                      id="industry-outcome-note"
                      value={outcomeDraft.note}
                      onChange={(e) => setOutcomeField("note", e.target.value)}
                      placeholder="仅写入本次实际结果批次"
                      className="mt-1 h-9 rounded-md bg-background text-[12.5px]"
                    />
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    onClick={() => {
                      void handleOutcome();
                    }}
                    disabled={outcomeMutation.isPending || !outcomeDraft.delivery.trim()}
                    className="h-9 rounded-md px-4 text-[12.5px]"
                  >
                    {outcomeMutation.isPending ? (
                      <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Save className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    登记实际结果
                  </Button>
                  <span className="text-[11px] leading-relaxed text-muted-foreground">
                    只记录实际结果与假设对照，
                    <strong className="font-medium text-foreground">不自动改规则</strong>
                    、不改写推荐或历史比较。
                  </span>
                </div>
                <ErrorBlock message={outcomeError} />
                {outcomeSummary?.notice ? (
                  <p className="mt-2 text-[11px] leading-relaxed text-muted-foreground">
                    {outcomeSummary.notice}
                  </p>
                ) : null}
              </div>

              {(outcomeSummary?.history ?? []).length > 0 ? (
                <div className="mt-3">
                  <h4 className="text-[12px] font-medium">
                    登记批次（{(outcomeSummary?.history ?? []).length}）
                  </h4>
                  <ul className="mt-1.5 divide-y divide-border rounded-md border border-border text-[11.5px]">
                    {[...(outcomeSummary?.history ?? [])].reverse().map((batch, i) => (
                      <li
                        key={batch.batch_id ?? `${batch.reported_at ?? "batch"}-${i}`}
                        className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2"
                      >
                        <span className="font-mono text-[10.5px] text-muted-foreground">
                          {fmtTime(batch.reported_at)}
                        </span>
                        <span>
                          实际交付 <strong className="font-mono">{batch.actual_delivery}</strong> {unit}
                        </span>
                        <span>
                          实际成本{" "}
                          {batch.actual_cost_fen == null ? "未登记" : `¥${fenToYuan(batch.actual_cost_fen)}`}
                        </span>
                        {batch.reason ? (
                          <span className="text-muted-foreground">原因：{batch.reason}</span>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </>
          )}
        </Panel>

        {/* ── STEP 09 报告 ───────────────────────────────────────────────── */}
        <Panel
          step="STEP 09 · 规则报告"
          title="生成、预览并下载报告"
          description="报告只汇总冻结数据、假设、比较、规则复核 notice、决策与结果记录，不含模型生成内容。PDF 导出依赖后端环境；失败会明确显示原因，不假装成功。Markdown 始终可预览与下载。"
        >
          {!detail || !decision ? (
            <p className="text-[12.5px] text-muted-foreground">
              先形成人工采纳决策，才能生成该决策的规则报告。
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  onClick={() => {
                    void handleCreateReport();
                  }}
                  disabled={createReportMutation.isPending}
                  className="h-9 rounded-md px-4 text-[12.5px]"
                >
                  {createReportMutation.isPending ? (
                    <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <FileText className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  生成规则报告（Markdown）
                </Button>
                <span className="text-[11px] leading-relaxed text-muted-foreground">
                  规则与已登记记录生成 · 未调用模型 · 报告是演练材料，不是采购/调拨或客户承诺
                </span>
              </div>
              <ErrorBlock message={reportError} />

              {!overview.capabilities.pdf_dependency_available ? (
                <p className="mt-2 text-[11.5px] leading-relaxed text-amber-700 dark:text-amber-400">
                  后端提示 PDF 依赖未就绪：点击“下载 PDF”会请求后端并在失败时显示真实原因；Markdown 仍可预览与下载。
                </p>
              ) : null}

              <h4 className="mt-4 text-[12px] font-medium">
                本决策的报告（{decisionReports.length}）
              </h4>
              {decisionReports.length === 0 ? (
                <p className="mt-2 text-[12px] text-muted-foreground">
                  尚未生成报告。点击上方“生成规则报告（Markdown）”。
                </p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {decisionReports.map((report) => {
                    const previewBusy = previewLoadingId === report.id;
                    const mdKey = `${report.id}:markdown`;
                    const pdfKey = `${report.id}:pdf`;
                    return (
                      <li
                        key={report.id}
                        className="flex flex-col gap-2 rounded-md border border-border bg-background/40 px-3.5 py-3 lg:flex-row lg:items-center lg:justify-between"
                      >
                        <div className="min-w-0">
                          <p className="text-[12.5px] font-medium">{report.title}</p>
                          <p className="mt-0.5 font-mono text-[10.5px] text-muted-foreground">
                            {fmtTime(report.created_at)} · {report.id}
                          </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              void handlePreviewReport(report);
                            }}
                            disabled={previewBusy}
                            className="h-8 rounded-md px-2.5 text-[11.5px]"
                          >
                            {previewBusy ? (
                              <Loader2 className="mr-1 h-3 w-3 animate-spin" aria-hidden="true" />
                            ) : (
                              <Eye className="mr-1 h-3 w-3" aria-hidden="true" />
                            )}
                            预览
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              void handleDownloadReport(report, "markdown");
                            }}
                            disabled={downloading === mdKey}
                            className="h-8 rounded-md px-2.5 text-[11.5px]"
                          >
                            {downloading === mdKey ? (
                              <Loader2 className="mr-1 h-3 w-3 animate-spin" aria-hidden="true" />
                            ) : (
                              <Download className="mr-1 h-3 w-3" aria-hidden="true" />
                            )}
                            下载 Markdown
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              void handleDownloadReport(report, "pdf");
                            }}
                            disabled={downloading === pdfKey}
                            className="h-8 rounded-md px-2.5 text-[11.5px]"
                          >
                            {downloading === pdfKey ? (
                              <Loader2 className="mr-1 h-3 w-3 animate-spin" aria-hidden="true" />
                            ) : (
                              <Download className="mr-1 h-3 w-3" aria-hidden="true" />
                            )}
                            下载 PDF
                          </Button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </>
          )}
        </Panel>

        {/* ── STEP 10 审计与边界 ─────────────────────────────────────────── */}
        <Panel
          step="STEP 10 · 审计与能力边界"
          title="审计记录与能力边界"
          description="所有请求的边界以 /overview.capabilities 为准；以下是前端展示的固定声明与后端审计记录。"
        >
          <div className="grid gap-5 lg:grid-cols-2">
            <div>
              <h4 className="text-[12px] font-medium">能力边界声明</h4>
              <ul className="mt-2 space-y-2 text-[12px] leading-relaxed text-muted-foreground">
                <li className="flex gap-2">
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-foreground">规则引擎：</strong>
                    {overview.capabilities.rules_engine
                      ? "可用——A/B/C 交付、缺口、成本与排序来自确定性规则和已登记输入，公式可展开核对；不是经营预测保证。"
                      : "当前不可用（请检查后端）。"}
                  </span>
                </li>
                <li className="flex gap-2">
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-foreground">AI：</strong>
                    {overview.capabilities.ai_provider_configured
                      ? "后端已配置模型，但本工作台的规则复核与报告仍不调用模型；不展示 AI 审核或 AI 报告结论。"
                      : "当前未配置模型；本工作台的规则复核由确定性规则完成，报告不包含模型生成内容。后端可选 AI 复核未在此页面启用。"}
                  </span>
                </li>
                <li className="flex gap-2">
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-foreground">不自动承诺 / 下单：</strong>
                    采纳只写演练决策回执与人工待办；不集成采购、调拨、ERP 或客户系统，不对外发送任何指令。
                  </span>
                </li>
                <li className="flex gap-2">
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-foreground">合成数据：</strong>
                    仅用于方法验证；不得据此对外承诺、下单或作为真实经营依据。
                  </span>
                </li>
                <li className="flex gap-2">
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-foreground">实际结果：</strong>
                    只登记与对照偏差，不自动改写规则、推荐或历史比较。
                  </span>
                </li>
                <li className="flex gap-2">
                  <span aria-hidden="true">·</span>
                  <span>
                    <strong className="font-medium text-foreground">PDF 导出：</strong>
                    {overview.capabilities.pdf_dependency_available
                      ? "后端依赖可用。"
                      : "后端依赖未就绪；下载失败会显示原因，不会假装成功。"}
                  </span>
                </li>
              </ul>
              {overview.notice ? (
                <p className="mt-3 rounded-md border border-border bg-background/40 px-3 py-2 text-[11.5px] leading-relaxed text-muted-foreground">
                  <span className="text-foreground">后端 notice：</span>
                  {overview.notice}
                </p>
              ) : null}
            </div>
            <div>
              <h4 className="text-[12px] font-medium">
                审计记录（{(overview.audit ?? []).length}）
              </h4>
              {(overview.audit ?? []).length === 0 ? (
                <p className="mt-2 text-[12px] text-muted-foreground">暂无审计记录。</p>
              ) : (
                <ul className="mt-1.5 max-h-[360px] divide-y divide-border overflow-y-auto rounded-md border border-border">
                  {(overview.audit ?? []).map((a) => (
                    <li key={a.id} className="px-3 py-2 text-[11.5px]">
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                        <span className="font-mono text-[10px] text-muted-foreground">
                          {fmtTime(a.created_at)}
                        </span>
                        <span className="font-mono text-[10.5px] text-brand">{a.action}</span>
                        <span className="text-muted-foreground">{a.actor ?? "—"}</span>
                        {a.entity_type ? (
                          <span className="text-muted-foreground">
                            {a.entity_type}
                            {a.entity_id ? ` · ${String(a.entity_id).slice(0, 8)}` : ""}
                          </span>
                        ) : null}
                      </div>
                      {a.detail && Object.keys(a.detail).length > 0 ? (
                        <p className="mt-0.5 break-all font-mono text-[10px] leading-relaxed text-muted-foreground">
                          {JSON.stringify(a.detail).slice(0, 240)}
                        </p>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </Panel>
      </div>

      <p className="mt-6 text-center text-[11px] leading-relaxed text-muted-foreground">
        本页为工业推演决策工作台：规则 / 假设下的演练，不是采购单、调拨单或客户承诺；合成数据仅用于方法验证。未调用模型。
      </p>

      {/* ── 报告预览 ─────────────────────────────────────────────────────── */}
      <Dialog
        open={Boolean(preview)}
        onOpenChange={(open) => {
          if (!open) setPreview(null);
        }}
      >
        <DialogContent className="max-h-[86vh] w-[min(92vw,860px)] max-w-3xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="pr-8 text-[15px]">{preview?.title ?? "报告预览"}</DialogTitle>
            <DialogDescription>
              规则报告预览 · 未调用模型 · 内容来自冻结数据与已登记记录（演练材料，不是采购/调拨或客户承诺）
            </DialogDescription>
          </DialogHeader>
          <div className="min-w-0 rounded-md border border-border bg-background/40 px-4 py-3">
            {preview ? <ChatMarkdown text={preview.content} /> : null}
          </div>
          {preview ? (
            <DialogFooter className="flex flex-wrap gap-2 sm:justify-end">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  if (preview) void handleDownloadReport(preview, "markdown");
                }}
                disabled={downloading === `${preview.id}:markdown`}
                className="h-8 rounded-md px-3 text-[12px]"
              >
                <Download className="mr-1 h-3 w-3" aria-hidden="true" />
                下载 Markdown
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  if (preview) void handleDownloadReport(preview, "pdf");
                }}
                disabled={downloading === `${preview.id}:pdf`}
                className="h-8 rounded-md px-3 text-[12px]"
              >
                <Download className="mr-1 h-3 w-3" aria-hidden="true" />
                下载 PDF
              </Button>
            </DialogFooter>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
