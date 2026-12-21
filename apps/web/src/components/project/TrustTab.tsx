import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Cpu,
  FileText,
  Fingerprint,
  Flag,
  GitBranch,
  History,
  Info,
  Layers,
  Link2,
  ListChecks,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type {
  SimulationRun,
  TrustCompletenessStatus,
  TrustGapItem,
  TrustSnapshot,
} from "@/lib/api";
import { parseApiError } from "@/lib/errors";
import { cn } from "@/lib/utils";

interface TrustTabProps {
  pid: string;
}

type CopyState = "idle" | "copied" | "failed";

/* ── 本地格式化与状态文案（仅服务于本视图，不对外导出） ── */

const CHECK_META: Record<
  "pass" | "warn" | "fail",
  { label: string; icon: LucideIcon; iconClass: string; textClass: string }
> = {
  pass: {
    label: "通过",
    icon: CheckCircle2,
    iconClass: "text-emerald-600 dark:text-emerald-400",
    textClass: "text-emerald-700 dark:text-emerald-300",
  },
  warn: {
    label: "需留意",
    icon: AlertTriangle,
    iconClass: "text-amber-600 dark:text-amber-400",
    textClass: "text-amber-700 dark:text-amber-300",
  },
  fail: {
    label: "未通过",
    icon: XCircle,
    iconClass: "text-destructive",
    textClass: "text-destructive",
  },
};

const COMPLETENESS_META: Record<
  TrustCompletenessStatus,
  {
    label: string;
    hint: string;
    panelClass: string;
    titleClass: string;
    segmentOnClass: string;
    icon: LucideIcon;
  }
> = {
  traced: {
    label: "主要链路可核对",
    hint: "全部检查项都找到了对应记录。可核对只说明记录链完整，不代表结论正确。",
    panelClass: "border-emerald-500/30 bg-emerald-500/[0.05]",
    titleClass: "text-emerald-700 dark:text-emerald-300",
    segmentOnClass: "bg-emerald-500",
    icon: ShieldCheck,
  },
  partial: {
    label: "部分可核对",
    hint: "部分检查项缺少对应记录，请结合下方缺口清单判断这次推演的证据边界。",
    panelClass: "border-amber-500/35 bg-amber-500/[0.06]",
    titleClass: "text-amber-700 dark:text-amber-300",
    segmentOnClass: "bg-amber-500",
    icon: ShieldAlert,
  },
  insufficient: {
    label: "记录不足",
    hint: "关键记录仍然缺失，当前不足以核对这次推演的依据。",
    panelClass: "border-border bg-muted/40",
    titleClass: "text-foreground",
    segmentOnClass: "bg-muted-foreground/70",
    icon: ShieldAlert,
  },
};

function toValidDate(iso?: string | null): Date | null {
  if (!iso) return null;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : date;
}

function formatDateTime(iso?: string | null): string {
  const date = toValidDate(iso);
  if (!date) return "未记录";
  return date.toLocaleString("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatShortDateTime(iso?: string | null): string {
  const date = toValidDate(iso);
  if (!date) return "—";
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatCount(value: number | null | undefined): string {
  return typeof value === "number" && Number.isFinite(value)
    ? value.toLocaleString("zh-CN")
    : "—";
}

function formatEstimate(value: number | null | undefined): string {
  return typeof value === "number" && Number.isFinite(value)
    ? value.toFixed(2)
    : "—";
}

function shortenHash(value?: string | null): string {
  const hash = (value ?? "").trim();
  if (!hash) return "";
  if (hash.length <= 20) return hash;
  return `${hash.slice(0, 10)}…${hash.slice(-6)}`;
}

/** 最近一次推演排在最前：优先按 created_at 倒序，缺失时间时保留服务端顺序。 */
function sortRunsByRecent(runs: SimulationRun[]): SimulationRun[] {
  const decorated = runs.map((run, index) => {
    const parsed = run.created_at ? Date.parse(run.created_at) : Number.NaN;
    return {
      run,
      index,
      timestamp: Number.isFinite(parsed) ? parsed : null,
    };
  });
  decorated.sort((a, b) => {
    if (a.timestamp !== null && b.timestamp !== null && a.timestamp !== b.timestamp) {
      return b.timestamp - a.timestamp;
    }
    if (a.timestamp !== null && b.timestamp === null) return -1;
    if (a.timestamp === null && b.timestamp !== null) return 1;
    return a.index - b.index;
  });
  return decorated.map((entry) => entry.run);
}

const RUN_STATUS_LABELS: Record<string, string> = {
  success: "成功",
  succeeded: "成功",
  completed: "已完成",
  done: "已完成",
  running: "进行中",
  in_progress: "进行中",
  pending: "等待中",
  queued: "排队中",
  failed: "失败",
  error: "出错",
  cancelled: "已取消",
  canceled: "已取消",
};

function runStatusLabel(status: string): string {
  return RUN_STATUS_LABELS[(status || "").toLowerCase()] ?? (status || "未知");
}

function runStatusTone(status: string): string {
  const s = (status || "").toLowerCase();
  if (["success", "succeeded", "completed", "done"].includes(s)) {
    return "border-emerald-500/30 text-emerald-700 dark:text-emerald-300";
  }
  if (["failed", "error", "cancelled", "canceled"].includes(s)) {
    return "border-destructive/35 text-destructive";
  }
  if (["running", "in_progress", "pending", "queued"].includes(s)) {
    return "border-amber-500/35 text-amber-700 dark:text-amber-300";
  }
  return "text-muted-foreground";
}

const REPORT_STATUS_LABELS: Record<string, string> = {
  complete: "已完成",
  completed: "已完成",
  done: "已完成",
  generating: "生成中",
  pending: "等待中",
  queued: "排队中",
  failed: "失败",
  error: "出错",
};

function reportTypeLabel(type: string): string {
  const t = (type || "").toLowerCase();
  if (t === "simple") return "简版报告";
  if (t === "detailed") return "详版报告";
  return type || "报告";
}

function reportStatusLabel(status: string): string {
  return REPORT_STATUS_LABELS[(status || "").toLowerCase()] ?? (status || "未知");
}

function gapTone(gap: TrustGapItem): {
  label: string;
  icon: LucideIcon;
  boxClass: string;
  iconClass: string;
  labelClass: string;
} {
  const s = (gap.severity || "").toLowerCase();
  if (s === "info") {
    return {
      label: "说明",
      icon: Info,
      boxClass: "border-sky-500/25 bg-sky-500/[0.05]",
      iconClass: "text-sky-600 dark:text-sky-400",
      labelClass: "text-sky-700 dark:text-sky-300",
    };
  }
  if (s === "critical" || s === "error" || s === "danger") {
    return {
      label: "严重",
      icon: AlertTriangle,
      boxClass: "border-destructive/30 bg-destructive/[0.05]",
      iconClass: "text-destructive",
      labelClass: "text-destructive",
    };
  }
  return {
    label: "需留意",
    icon: AlertTriangle,
    boxClass: "border-amber-500/30 bg-amber-500/[0.06]",
    iconClass: "text-amber-600 dark:text-amber-400",
    labelClass: "text-amber-700 dark:text-amber-300",
  };
}

/**
 * 复制文本：优先使用 navigator.clipboard，不可用或被拒绝时退回
 * 临时 textarea + document.execCommand("copy")。
 */
async function copyTextToClipboard(text: string): Promise<boolean> {
  if (!text) return false;
  if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      /* 非安全上下文或权限被拒时继续走回退方案 */
    }
  }
  if (typeof document === "undefined") return false;
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.top = "0";
  textarea.style.left = "-9999px";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  try {
    textarea.focus();
    textarea.select();
    textarea.setSelectionRange(0, text.length);
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    document.body.removeChild(textarea);
    previousFocus?.focus({ preventScroll: true });
  }
}

/* ── 小型展示组件 ── */

function SectionCard({
  title,
  description,
  icon: Icon,
  aside,
  className,
  children,
}: {
  title: string;
  description?: string;
  icon?: LucideIcon;
  aside?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section
      className={cn(
        "flex min-w-0 flex-col rounded-xl border border-border bg-card text-card-foreground",
        className,
      )}
    >
      <div className="flex items-start justify-between gap-3 px-4 pb-2 pt-4 sm:px-5">
        <div className="min-w-0">
          <h3 className="flex items-center gap-2 text-sm font-semibold tracking-tight text-foreground">
            {Icon && (
              <Icon
                className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400"
                aria-hidden="true"
              />
            )}
            {title}
          </h3>
          {description && (
            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{description}</p>
          )}
        </div>
        {aside && <div className="shrink-0 pt-0.5">{aside}</div>}
      </div>
      <div className="flex-1 px-4 pb-4 sm:px-5 sm:pb-5">{children}</div>
    </section>
  );
}

function EmptyNote({
  icon: Icon = Info,
  children,
}: {
  icon?: LucideIcon;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border bg-muted/20 px-4 py-8 text-center">
      <Icon className="h-5 w-5 text-muted-foreground/70" aria-hidden="true" />
      <div className="max-w-md text-xs leading-relaxed text-muted-foreground">{children}</div>
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-border bg-card px-3 py-2.5">
      <div className="text-[11px] text-muted-foreground">{label}</div>
      <div className="mt-1 font-mono text-lg font-semibold leading-none tabular-nums text-foreground">
        {value}
      </div>
    </div>
  );
}

function ErrorBlock({
  title,
  error,
  onRetry,
  retrying,
}: {
  title: string;
  error: unknown;
  onRetry: () => void;
  retrying: boolean;
}) {
  const parsed = parseApiError(error);
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-destructive/[0.04] p-5 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex min-w-0 items-start gap-3">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-destructive" aria-hidden="true" />
        <div className="min-w-0">
          <div className="text-sm font-medium text-foreground">{title}</div>
          <div className="mt-1 break-words text-xs leading-relaxed text-muted-foreground">
            {parsed.message}
          </div>
          {parsed.hint && (
            <div className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{parsed.hint}</div>
          )}
        </div>
      </div>
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={onRetry}
        disabled={retrying}
        className="shrink-0"
      >
        {retrying ? <Loader2 className="animate-spin" /> : <RefreshCw />}
        {retrying ? "重试中…" : "重试"}
      </Button>
    </div>
  );
}

function TrustLoading() {
  return (
    <div role="status" aria-live="polite" className="space-y-4">
      <div className="rounded-xl border border-border bg-card p-5">
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          正在核对这次推演的记录…
        </div>
        <div className="mt-4 h-7 w-48 animate-pulse rounded-md bg-muted" aria-hidden="true" />
        <div className="mt-3 h-2 w-full animate-pulse rounded-full bg-muted" aria-hidden="true" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {[0, 1].map((key) => (
          <div
            key={key}
            className="h-40 animate-pulse rounded-xl border border-border bg-muted/30"
            aria-hidden="true"
          />
        ))}
      </div>
      <span className="sr-only">正在加载可信度记录</span>
    </div>
  );
}

function RunSelector({
  runs,
  value,
  selectedRun,
  onChange,
  onRefresh,
  refreshing,
}: {
  runs: SimulationRun[];
  value: string | null;
  selectedRun: SimulationRun | null;
  onChange: (id: string) => void;
  onRefresh: () => void;
  refreshing: boolean;
}) {
  return (
    <section
      aria-label="选择要核对的推演"
      className="rounded-xl border border-border bg-card p-3 sm:p-4"
    >
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:gap-4">
        <div className="min-w-0 flex-1 space-y-1.5">
          <label
            htmlFor="trust-run-select"
            className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground"
          >
            <History className="h-3.5 w-3.5" aria-hidden="true" />
            选择推演
          </label>
          <select
            id="trust-run-select"
            value={value ?? ""}
            onChange={(event) => onChange(event.target.value)}
            className="h-10 w-full rounded-lg border border-input bg-background px-3 text-sm text-foreground shadow-sm outline-none transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background md:max-w-xl"
          >
            {runs.map((run) => (
              <option key={run.id} value={run.id}>
                {`${run.run_name || "未命名推演"} · ${run.status} · 第 ${run.current_round}/${run.max_rounds} 轮`}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-2 md:justify-end md:pb-1">
          {selectedRun && (
            <>
              <Badge
                variant="outline"
                className={cn("text-[10px] font-medium", runStatusTone(selectedRun.status))}
                title={`运行状态：${selectedRun.status}`}
              >
                {runStatusLabel(selectedRun.status)}
              </Badge>
              <span className="text-xs tabular-nums text-muted-foreground">
                第 {selectedRun.current_round}/{selectedRun.max_rounds} 轮
              </span>
              {selectedRun.created_at && (
                <span className="text-xs text-muted-foreground">
                  · {formatShortDateTime(selectedRun.created_at)}
                </span>
              )}
            </>
          )}
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={onRefresh}
            disabled={refreshing}
            className="h-8 px-2 text-xs text-muted-foreground"
            aria-label="刷新推演记录与可信度记录"
          >
            {refreshing ? <Loader2 className="animate-spin" /> : <RefreshCw />}
            刷新
          </Button>
        </div>
      </div>
      <p className="mt-2 text-[11px] leading-relaxed text-muted-foreground">
        默认选中最近一次推演（按创建时间倒序）。可在上方切换其他运行，逐次核对各自的记录。
      </p>
    </section>
  );
}

function ChipRow({ label, items }: { label: string; items: string[] }) {
  return (
    <div className="flex flex-wrap items-start gap-1.5">
      <span className="w-16 shrink-0 pt-1 text-[11px] text-muted-foreground">{label}</span>
      {items.length > 0 ? (
        items.map((item) => (
          <span
            key={item}
            className="max-w-full break-all rounded-md border border-border bg-muted/40 px-1.5 py-0.5 font-mono text-[11px] leading-relaxed text-foreground"
          >
            {item}
          </span>
        ))
      ) : (
        <span className="pt-0.5 text-[11px] text-muted-foreground">未记录</span>
      )}
    </div>
  );
}

/* ── 完整度面板 ── */

function CompletenessPanel({ trust }: { trust: TrustSnapshot }) {
  const { completeness, checks } = trust;
  const meta = COMPLETENESS_META[completeness.status] ?? COMPLETENESS_META.insufficient;
  const total = Math.max(0, completeness.total);
  const passCount = checks.filter((check) => check.status === "pass").length;
  const SegmentIcon = meta.icon;

  return (
    <section
      aria-labelledby="trust-completeness-heading"
      className={cn("rounded-xl border p-4 sm:p-5", meta.panelClass)}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div
            id="trust-completeness-heading"
            className="text-xs font-medium uppercase tracking-wider text-muted-foreground"
          >
            可核对项
          </div>
          <div className="mt-1 flex items-center gap-2">
            <SegmentIcon
              className={cn("h-5 w-5 shrink-0", meta.titleClass)}
              aria-hidden="true"
            />
            <h3 className={cn("font-serif text-xl font-semibold sm:text-2xl", meta.titleClass)}>
              {meta.label}
            </h3>
          </div>
          <p className="mt-1 max-w-xl text-xs leading-relaxed text-muted-foreground sm:text-sm">
            {meta.hint}
          </p>
        </div>
        <div className="shrink-0 sm:pl-4 sm:text-right">
          <div className="font-mono text-2xl font-semibold tabular-nums text-foreground sm:text-3xl">
            {completeness.passed}
            <span className="mx-1 text-base font-normal text-muted-foreground">/</span>
            <span className="text-base font-normal text-muted-foreground sm:text-lg">
              {completeness.total}
            </span>
          </div>
          <div className="text-[11px] text-muted-foreground">项检查通过</div>
        </div>
      </div>

      <div
        className="mt-4 flex flex-wrap gap-1.5"
        role="img"
        aria-label={`共 ${completeness.total} 项检查，通过 ${completeness.passed} 项`}
      >
        {checks.map((check) => (
          <span
            key={check.code}
            title={`${check.label}：${CHECK_META[check.status].label}`}
            className={cn(
              "h-1.5 min-w-[1rem] flex-1 rounded-full",
              check.status === "pass"
                ? meta.segmentOnClass
                : check.status === "warn"
                  ? "bg-amber-500"
                  : "bg-destructive/80",
            )}
          />
        ))}
      </div>
      {total === 0 && (
        <p className="mt-3 text-xs text-muted-foreground">接口未返回可核对项。</p>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted-foreground">
        <span>{completeness.label}</span>
        <span className="hidden text-border sm:inline" aria-hidden="true">
          ·
        </span>
        <span>
          清单中 {passCount} 项标记为通过
        </span>
      </div>
    </section>
  );
}

/* ── 可信度内容 ── */

function TrustContent({
  trust,
  copyState,
  onCopyFingerprint,
}: {
  trust: TrustSnapshot;
  copyState: CopyState;
  onCopyFingerprint: (fingerprint: string) => void;
}) {
  const { reproducibility, reports, branches } = trust;
  const checks = trust.checks ?? [];
  const gaps = trust.gaps ?? [];
  const states = reproducibility.world_states ?? [];
  const modelCalls = reproducibility.model_calls;
  const providers = modelCalls?.providers ?? [];
  const models = modelCalls?.models ?? [];
  const fingerprint = reproducibility.config_fingerprint || "";
  const snapshotPresent = reproducibility.scenario_snapshot_present;
  const stateCount = states.length;

  return (
    <div className="space-y-4">
      <CompletenessPanel trust={trust} />

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <MiniStat label="时间线事件" value={formatCount(trust.event_count)} />
        <MiniStat label="世界状态" value={formatCount(stateCount)} />
        <MiniStat label="报告" value={formatCount(reports.length)} />
        <MiniStat label="分支" value={formatCount(branches.length)} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard
          title="核对清单"
          description="逐项检查记录是否齐全；每个状态只代表记录是否存在，不是评分。"
          icon={ListChecks}
        >
          {checks.length === 0 ? (
            <EmptyNote icon={ListChecks}>接口未返回核对清单。</EmptyNote>
          ) : (
            <ul className="divide-y divide-border/70">
              {checks.map((check) => {
                const meta = CHECK_META[check.status] ?? CHECK_META.warn;
                const StatusIcon = meta.icon;
                return (
                  <li key={check.code} className="flex items-start gap-3 py-2.5 first:pt-0 last:pb-0">
                    <StatusIcon
                      className={cn("mt-0.5 h-4 w-4 shrink-0", meta.iconClass)}
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
                        <span className="text-sm font-medium leading-snug text-foreground">
                          {check.label}
                        </span>
                        <span className={cn("shrink-0 text-[11px] font-medium", meta.textClass)}>
                          {meta.label}
                        </span>
                      </div>
                      {check.detail && (
                        <p className="mt-1 break-words text-xs leading-relaxed text-muted-foreground">
                          {check.detail}
                        </p>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </SectionCard>

        <SectionCard
          title="缺口清单"
          description="记录中缺失或不足的部分。这里只反映已登记的缺口。"
          icon={AlertTriangle}
          aside={
            gaps.length > 0 ? (
              <Badge variant="secondary" className="text-[10px]">
                {gaps.length} 项
              </Badge>
            ) : undefined
          }
        >
          {gaps.length === 0 ? (
            <div className="flex items-start gap-2.5 rounded-lg border border-emerald-500/25 bg-emerald-500/[0.05] p-3">
              <CheckCircle2
                className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400"
                aria-hidden="true"
              />
              <div>
                <div className="text-sm font-medium text-foreground">未记录到缺口</div>
                <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">
                  当前记录没有标记缺失项；这只说明没有登记缺口，不等于外部事实核验。
                </p>
              </div>
            </div>
          ) : (
            <ul className="space-y-2.5">
              {gaps.map((gap, index) => {
                const tone = gapTone(gap);
                const GapIcon = tone.icon;
                return (
                  <li
                    key={`${gap.code}-${index}`}
                    className={cn("flex items-start gap-2.5 rounded-lg border p-3", tone.boxClass)}
                  >
                    <GapIcon
                      className={cn("mt-0.5 h-4 w-4 shrink-0", tone.iconClass)}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium leading-snug text-foreground">
                          {gap.title}
                        </span>
                        <span className={cn("text-[10px] font-medium", tone.labelClass)}>
                          {tone.label}
                        </span>
                      </div>
                      {gap.detail && (
                        <p className="mt-1 break-words text-xs leading-relaxed text-muted-foreground">
                          {gap.detail}
                        </p>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </SectionCard>
      </div>

      <SectionCard
        title="配置与上下文"
        description="已登记配置的指纹、场景快照摘要与项目当前材料上下文。"
        icon={Fingerprint}
      >
        <div className="space-y-3">
          <div className="min-w-0 rounded-lg border border-border bg-muted/30 p-3">
            <div className="flex items-center justify-between gap-2">
              <div className="text-xs font-medium text-muted-foreground">配置指纹</div>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onCopyFingerprint(fingerprint)}
                disabled={!fingerprint}
                className="h-7 px-2 text-xs"
                aria-label={copyState === "copied" ? "已复制配置指纹" : "复制配置指纹"}
              >
                {copyState === "copied" ? (
                  <Check className="text-emerald-600 dark:text-emerald-400" />
                ) : (
                  <Copy />
                )}
                {copyState === "copied" ? "已复制" : "复制"}
              </Button>
            </div>
            <code className="mt-1.5 block select-all break-all rounded-md border border-border/70 bg-background/70 px-2 py-1.5 font-mono text-[11px] leading-relaxed text-foreground">
              {fingerprint || "未记录配置指纹"}
            </code>
            <div
              aria-live="polite"
              className={cn(
                "mt-1.5 min-h-[1rem] text-[11px] leading-relaxed",
                copyState === "failed" ? "text-destructive" : "text-muted-foreground",
              )}
            >
              {copyState === "copied"
                ? "已复制完整指纹到剪贴板。"
                : copyState === "failed"
                  ? "复制失败，请手动选择上方指纹文本复制。"
                  : "对已登记的 config_json 计算 SHA-256，用于核对当前记录的配置是否一致；不代表已固定完整运行清单。"}
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="min-w-0 rounded-lg border border-border p-3">
              <div className="text-xs font-medium text-muted-foreground">场景快照摘要</div>
              <div className="mt-2">
                {snapshotPresent ? (
                  <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/30 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    已登记
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/35 px-2 py-0.5 text-xs font-medium text-amber-700 dark:text-amber-300">
                    <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                    未登记
                  </span>
                )}
              </div>
              <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                {snapshotPresent
                  ? "配置中带有非空的 scenario_snapshot_summary，可据此查看场景摘要。"
                  : "配置中没有非空的 scenario_snapshot_summary。"}
              </p>
            </div>
            <div className="min-w-0 rounded-lg border border-border p-3">
              <div className="text-xs font-medium text-muted-foreground">
                项目当前材料（项目级）
              </div>
              <div className="mt-2 flex items-baseline gap-1.5">
                <span className="font-mono text-xl font-semibold leading-none tabular-nums text-foreground">
                  {formatCount(reproducibility.input_document_count)}
                </span>
                <span className="text-xs text-muted-foreground">份文档</span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                这是项目当前的材料数，属于项目级上下文，不是该次运行固定的输入清单。
              </p>
            </div>
          </div>
        </div>
      </SectionCard>

      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard
          title="世界状态标识"
          description="按轮次列出已登记的 state_hash 字段；只确认字段存在，未重算内容哈希或验证前后链接。"
          icon={Layers}
          aside={
            <Badge variant="secondary" className="text-[10px]">
              {stateCount} 个状态
            </Badge>
          }
        >
          {states.length === 0 ? (
            <EmptyNote icon={Layers}>
              尚未登记世界状态记录。
            </EmptyNote>
          ) : (
            <ol className="relative mt-1">
              {states.map((state, index) => {
                const hash = (state.state_hash ?? "").trim();
                const hasHash = hash.length > 0;
                return (
                  <li
                    key={state.id || `world-state-${index}`}
                    className="relative flex gap-3 pb-4 last:pb-0"
                  >
                    {index < states.length - 1 && (
                      <span
                        aria-hidden="true"
                        className="absolute left-[9px] top-5 h-[calc(100%-12px)] w-px bg-border"
                      />
                    )}
                    <span
                      aria-hidden="true"
                      className={cn(
                        "relative z-10 mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border",
                        state.is_checkpoint
                          ? "border-emerald-500/60 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                          : "border-border bg-card text-muted-foreground",
                      )}
                    >
                      {state.is_checkpoint ? (
                        <Flag className="h-2.5 w-2.5" />
                      ) : (
                        <span className="h-1.5 w-1.5 rounded-full bg-current opacity-60" />
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                        <span className="text-sm font-medium text-foreground">
                          第 {state.round_no} 轮
                        </span>
                        {state.is_checkpoint ? (
                          <span className="inline-flex items-center rounded-md border border-emerald-500/35 px-1.5 py-0.5 text-[10px] font-medium leading-none text-emerald-700 dark:text-emerald-300">
                            检查点
                          </span>
                        ) : (
                          <span className="text-[11px] text-muted-foreground">状态记录</span>
                        )}
                      </div>
                      {hasHash ? (
                        <code
                          className="mt-1 inline-block max-w-full select-all break-all font-mono text-[11px] leading-relaxed text-muted-foreground"
                          title={hash}
                          aria-label={`世界状态标识 ${hash}`}
                        >
                          {shortenHash(hash)}
                        </code>
                      ) : (
                        <div className="mt-1 flex items-center gap-1 text-[11px] text-amber-700 dark:text-amber-300">
                          <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
                          未登记 state_hash 标识
                        </div>
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </SectionCard>

        <SectionCard
          title="模型调用"
          description="按本次运行聚合的调用记录：数量、回退、提供方与模型。"
          icon={Cpu}
        >
          <div className="grid grid-cols-2 gap-2">
            <MiniStat label="调用总数" value={formatCount(modelCalls?.total)} />
            <MiniStat label="成功" value={formatCount(modelCalls?.succeeded)} />
            <MiniStat label="回退调用" value={formatCount(modelCalls?.fallback_used)} />
            <MiniStat label="Token 总数" value={formatCount(modelCalls?.total_tokens)} />
          </div>
          <div className="mt-3 space-y-2 rounded-lg border border-border p-3">
            <ChipRow label="提供方" items={providers} />
            <ChipRow label="模型" items={models} />
          </div>
          {(!modelCalls || modelCalls.total === 0) && (
            <p className="mt-2 text-[11px] leading-relaxed text-muted-foreground">
              本次运行未记录模型调用，因此无法核对使用了哪些提供方与模型。
            </p>
          )}
        </SectionCard>
      </div>

      <SectionCard
        title="报告引用"
        description="报告中的引用数量，以及其中能映射回本次运行事件的数量。"
        icon={FileText}
        aside={
          <span className="text-[11px] tabular-nums text-muted-foreground">
            时间线事件 {formatCount(trust.event_count)} 条
          </span>
        }
      >
        {reports.length === 0 ? (
          <EmptyNote icon={FileText}>
            尚未生成报告，因此没有可列出的引用。时间线事件也无法通过报告引用回溯。
          </EmptyNote>
        ) : (
          <ul className="space-y-2">
            {reports.map((report) => (
              <li
                key={report.id}
                className="flex flex-col gap-2 rounded-lg border border-border bg-background/40 p-3 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="flex min-w-0 items-start gap-2.5">
                  <FileText
                    className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <div className="break-words text-sm font-medium leading-snug text-foreground">
                      {report.title || "未命名报告"}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[11px] text-muted-foreground">
                      <span>{reportTypeLabel(report.report_type)}</span>
                      <span aria-hidden="true">·</span>
                      <span>{reportStatusLabel(report.status)}</span>
                      {report.has_generation_metrics && (
                        <>
                          <span aria-hidden="true">·</span>
                          <span>含生成指标</span>
                        </>
                      )}
                      {report.citation_count === 0 && (
                        <span className="text-amber-700 dark:text-amber-300">· 未附引用</span>
                      )}
                    </div>
                  </div>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-x-3 gap-y-1 pl-6 text-[11px] sm:flex-col sm:items-end sm:gap-0.5 sm:pl-0 sm:text-right">
                  <span className="text-muted-foreground">
                    引用{" "}
                    <span className="font-mono font-medium tabular-nums text-foreground">
                      {formatCount(report.citation_count)}
                    </span>{" "}
                    条
                  </span>
                  <span
                    className={cn(
                      report.citation_count > 0 && report.event_citations_mapped === 0
                        ? "text-amber-700 dark:text-amber-300"
                        : "text-muted-foreground",
                    )}
                  >
                    可映射到本运行事件{" "}
                    <span className="font-mono font-medium tabular-nums">
                      {formatCount(report.event_citations_mapped)}
                    </span>{" "}
                    条
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>

      <SectionCard
        title="分支估计"
        description="概率与风险来自分支摘要，均为模型估计，不是对未来结果的预测。"
        icon={GitBranch}
        aside={
          <Badge variant="secondary" className="text-[10px]">
            {branches.length} 个分支
          </Badge>
        }
      >
        {branches.length === 0 ? (
          <EmptyNote icon={GitBranch}>本次运行没有记录到分支估计。</EmptyNote>
        ) : (
          <div className="-mx-4 overflow-x-auto sm:-mx-5">
            <div className="inline-block min-w-full px-4 align-middle sm:px-5">
              <table className="w-full min-w-[600px] border-collapse text-left text-sm">
                <caption className="sr-only">
                  分支的模型估计（概率、风险）与事件引用情况
                </caption>
                <thead>
                  <tr className="border-b border-border text-[11px] font-medium text-muted-foreground">
                    <th scope="col" rowSpan={2} className="py-2 pr-3 align-bottom font-medium">
                      分支
                    </th>
                    <th
                      scope="colgroup"
                      colSpan={2}
                      className="border-l border-border py-2 text-center font-medium"
                    >
                      模型估计
                    </th>
                    <th scope="col" rowSpan={2} className="py-2 pl-3 align-bottom font-medium">
                      事件引用
                    </th>
                  </tr>
                  <tr className="border-b border-border text-[11px] font-medium text-muted-foreground">
                    <th
                      scope="col"
                      className="border-l border-border px-3 py-2 text-right font-medium"
                    >
                      概率
                    </th>
                    <th scope="col" className="px-3 py-2 text-right font-medium">
                      风险
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/70">
                  {branches.map((branch) => (
                    <tr key={branch.id}>
                      <th
                        scope="row"
                        className="max-w-[220px] break-words py-2.5 pr-3 text-left align-middle text-sm font-medium text-foreground"
                      >
                        {branch.branch_name || "未命名分支"}
                      </th>
                      <td
                        className="border-l border-border/70 px-3 py-2.5 text-right align-middle font-mono text-sm tabular-nums text-foreground"
                        title={branch.probability_score == null ? "未记录" : "模型估计：概率"}
                      >
                        {formatEstimate(branch.probability_score)}
                      </td>
                      <td
                        className="px-3 py-2.5 text-right align-middle font-mono text-sm tabular-nums text-foreground"
                        title={branch.risk_score == null ? "未记录" : "模型估计：风险"}
                      >
                        {formatEstimate(branch.risk_score)}
                      </td>
                      <td className="py-2.5 pl-3 align-middle">
                        {branch.has_evidence_reference ? (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 dark:text-emerald-300">
                            <Link2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            已附事件引用
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-700 dark:text-amber-300">
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            未附事件引用
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
        <p className="mt-3 text-[11px] leading-relaxed text-muted-foreground">
          概率与风险仅作“模型估计”展示；未附事件引用的分支没有事件依据，不能当作预测。
        </p>
      </SectionCard>

      <footer className="flex flex-col gap-2 rounded-xl border border-border bg-muted/30 px-4 py-3.5 sm:flex-row sm:items-start sm:gap-3">
        <Info
          className="mt-0.5 hidden h-4 w-4 shrink-0 text-muted-foreground sm:block"
          aria-hidden="true"
        />
        <div className="min-w-0 space-y-1">
          <p className="text-xs leading-relaxed text-muted-foreground">
            <span className="font-medium text-foreground">说明：</span>
            {trust.disclaimer}
          </p>
          <p className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-muted-foreground">
            <span>接口版本 {trust.schema_version || "—"}</span>
            <span>生成于 {formatDateTime(trust.generated_at)}</span>
            <span>
              运行 ID{" "}
              <span className="select-all font-mono" title={trust.run_id}>
                {shortenHash(trust.run_id)}
              </span>
            </span>
          </p>
        </div>
      </footer>
    </div>
  );
}

/* ── 入口 ── */

export function TrustTab({ pid }: TrustTabProps) {
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [copyState, setCopyState] = useState<CopyState>("idle");
  const copyTimer = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (copyTimer.current !== null) window.clearTimeout(copyTimer.current);
    },
    [],
  );

  /** 与 useSimulationRuns 共享同一缓存键，避免重复拉取与状态不一致。 */
  const runsQuery = useQuery({
    queryKey: ["simulationRuns", pid],
    queryFn: () => api.listSimulations(pid),
    enabled: Boolean(pid),
  });

  const runs = useMemo(() => sortRunsByRecent(runsQuery.data ?? []), [runsQuery.data]);
  const selectedFromList =
    selectedRunId && runs.some((run) => run.id === selectedRunId) ? selectedRunId : null;
  const effectiveRunId = selectedFromList ?? runs[0]?.id ?? null;
  const selectedRun = runs.find((run) => run.id === effectiveRunId) ?? null;

  const trustQuery = useQuery({
    queryKey: ["runTrust", pid, effectiveRunId],
    queryFn: () => api.getRunTrust(pid, effectiveRunId as string),
    enabled: Boolean(pid) && Boolean(effectiveRunId),
  });

  const handleCopyFingerprint = useCallback(async (fingerprint: string) => {
    if (!fingerprint) return;
    const ok = await copyTextToClipboard(fingerprint);
    setCopyState(ok ? "copied" : "failed");
    if (copyTimer.current !== null) window.clearTimeout(copyTimer.current);
    copyTimer.current = window.setTimeout(() => setCopyState("idle"), 2400);
  }, []);

  const handleSelectRun = (runId: string) => {
    setSelectedRunId(runId);
    setCopyState("idle");
  };

  const handleRefresh = () => {
    void runsQuery.refetch();
    if (effectiveRunId) void trustQuery.refetch();
  };

  return (
    <div className="mx-auto w-full max-w-5xl space-y-4 p-3 pb-10 sm:p-4 md:p-6">
      <header className="flex flex-col gap-1.5">
        <div className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
          可信度 · 记录核对
        </div>
        <h2 className="font-serif text-2xl font-semibold tracking-tight text-foreground sm:text-[28px] sm:leading-tight">
          可回看的记录核对
        </h2>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          这里列出一次推演登记了什么配置、哪些状态标识、调用了哪些模型，以及报告引用能回到哪些事件。它记录的是
          <span className="font-medium text-foreground">可核对的依据</span>
          ，不是对结论正确性的保证。
        </p>
      </header>

      {runsQuery.isPending ? (
        <div
          role="status"
          aria-live="polite"
          className="flex items-center gap-2 rounded-xl border border-border bg-card px-4 py-5 text-xs text-muted-foreground"
        >
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          正在读取推演记录…
        </div>
      ) : runsQuery.isError ? (
        <ErrorBlock
          title="无法读取推演记录"
          error={runsQuery.error}
          onRetry={() => void runsQuery.refetch()}
          retrying={runsQuery.isFetching}
        />
      ) : runs.length === 0 ? (
        <div className="flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-border bg-card/60 px-6 py-14 text-center">
          <div className="flex h-11 w-11 items-center justify-center rounded-full border border-border bg-muted/50 text-muted-foreground">
            <History className="h-5 w-5" aria-hidden="true" />
          </div>
          <h3 className="text-sm font-semibold text-foreground">还没有可核对的推演记录</h3>
          <p className="max-w-md text-xs leading-relaxed text-muted-foreground">
            完成一次推演后，这里会显示配置指纹、世界状态哈希、模型调用与报告引用清单。可先到「角色管理」发起推演，再回到这里核对。
          </p>
        </div>
      ) : (
        <>
          <RunSelector
            runs={runs}
            value={effectiveRunId}
            selectedRun={selectedRun}
            onChange={handleSelectRun}
            onRefresh={handleRefresh}
            refreshing={runsQuery.isFetching || trustQuery.isFetching}
          />

          {!effectiveRunId ? (
            <div className="flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-border bg-card/60 px-6 py-12 text-center">
              <h3 className="text-sm font-semibold text-foreground">尚未选择推演</h3>
              <p className="max-w-md text-xs leading-relaxed text-muted-foreground">
                请在上方的推演选择器中选择一次运行，查看对应的可信度记录。
              </p>
            </div>
          ) : trustQuery.isPending ? (
            <TrustLoading />
          ) : trustQuery.isError ? (
            <ErrorBlock
              title="无法读取这次推演的可信度记录"
              error={trustQuery.error}
              onRetry={() => void trustQuery.refetch()}
              retrying={trustQuery.isFetching}
            />
          ) : trustQuery.data ? (
            <TrustContent
              trust={trustQuery.data}
              copyState={copyState}
              onCopyFingerprint={(fingerprint) => void handleCopyFingerprint(fingerprint)}
            />
          ) : (
            <div className="flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-border bg-card/60 px-6 py-12 text-center">
              <h3 className="text-sm font-semibold text-foreground">暂无可展示的可信度记录</h3>
              <p className="max-w-md text-xs leading-relaxed text-muted-foreground">
                请重新选择一次推演，或点击上方「刷新」重新读取。
              </p>
            </div>
          )}
        </>
      )}
    </div>
  );
}
