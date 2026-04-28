import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Badge,
  Button,
  Input,
  Switch,
  Label,
  EmptyState,
  Spinner,
  IconSymbol,
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  CodeBlock,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";
import {
  observability,
  type LlmCallTrace,
  type ScenarioConfigError,
  type SimulationMetrics,
  type LlmTaskType,
} from "@/api";
import { cn } from "@/lib/utils";

/**
 * LogsPage（可观测性）— Phase 5a
 *
 * 业务约定（notes 11.8）：
 *   - 默认 4 秒自动刷新（可关）
 *   - 列表 limit=400
 *   - level 过滤：info / warn / error，其中 fallback_used=true 视作 warn
 *   - 展示字段：task_type / mode / provider_code / model_code / latency_ms /
 *               total_tokens / cache_hit / fallback_used / error_code
 */

type LevelFilter = "all" | "info" | "warn" | "error";

const REFRESH_INTERVAL = 4000;

export default function LogsPage() {
  const [tab, setTab] = useState<"llm" | "scenario" | "metrics">("llm");
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [search, setSearch] = useState("");
  const [level, setLevel] = useState<LevelFilter>("all");
  const [activeTrace, setActiveTrace] = useState<LlmCallTrace | null>(null);
  const [activeError, setActiveError] = useState<ScenarioConfigError | null>(null);
  const [runIdInput, setRunIdInput] = useState("");
  const [metricsRunId, setMetricsRunId] = useState<string | null>(null);

  /* ===== LLM Calls ===== */
  const llmQuery = useQuery({
    queryKey: ["observability", "llm-calls"],
    queryFn: () => observability.listLlmCalls(400),
    refetchInterval: autoRefresh && tab === "llm" ? REFRESH_INTERVAL : false,
  });

  /* ===== Scenario Errors ===== */
  const errQuery = useQuery({
    queryKey: ["observability", "scenario-errors"],
    queryFn: () => observability.listScenarioErrors(100),
    refetchInterval: autoRefresh && tab === "scenario" ? REFRESH_INTERVAL : false,
  });

  /* ===== Simulation Metrics（按 run_id 查询） ===== */
  const metricsQuery = useQuery({
    queryKey: ["observability", "metrics", metricsRunId],
    queryFn: () => observability.getSimulationMetrics(metricsRunId!),
    enabled: !!metricsRunId,
  });

  /* ===== LLM 调用过滤 ===== */
  const filteredCalls = useMemo(() => {
    const items = llmQuery.data ?? [];
    return items.filter((it) => {
      if (level !== "all") {
        const lvl = traceLevel(it);
        if (lvl !== level) return false;
      }
      if (search.trim()) {
        const q = search.trim().toLowerCase();
        const hay = [
          it.task_type,
          it.mode,
          it.provider_code,
          it.model_code,
          it.error_code,
          it.error_message,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [llmQuery.data, level, search]);

  // 切换 tab 时清空过滤项（仅 search）以避免误判
  useEffect(() => {
    setSearch("");
  }, [tab]);

  return (
    <>
      <PlaceholderAppBar title="Observability" />
      <div className="p-margin space-y-margin">
        <header className="flex items-end justify-between gap-stack-md">
          <div>
            <h1 className="font-h1 text-h1 text-on-surface tracking-tight">可观测性</h1>
            <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
              LLM 调用日志 / 仿真各阶段指标 / 场景配置错误。
            </p>
          </div>
          <div className="flex items-center gap-stack-md">
            <div className="flex items-center gap-2">
              <Switch
                id="auto-refresh"
                checked={autoRefresh}
                onCheckedChange={setAutoRefresh}
              />
              <Label htmlFor="auto-refresh" className="cursor-pointer">
                4s 自动刷新
              </Label>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                llmQuery.refetch();
                errQuery.refetch();
                if (metricsRunId) metricsQuery.refetch();
              }}
            >
              <IconSymbol name="refresh" size={14} />
              立即刷新
            </Button>
          </div>
        </header>

        <Tabs value={tab} onValueChange={(v) => setTab(v as typeof tab)}>
          <TabsList>
            <TabsTrigger value="llm">
              <IconSymbol name="psychology" size={14} className="mr-1" />
              LLM 调用 ({llmQuery.data?.length ?? 0})
            </TabsTrigger>
            <TabsTrigger value="scenario">
              <IconSymbol name="error" size={14} className="mr-1" />
              场景错误 ({errQuery.data?.length ?? 0})
            </TabsTrigger>
            <TabsTrigger value="metrics">
              <IconSymbol name="speed" size={14} className="mr-1" />
              仿真指标
            </TabsTrigger>
          </TabsList>

          {/* === LLM 调用 === */}
          <TabsContent value="llm">
            <Card>
              <CardHeader>
                <CardTitle>
                  <IconSymbol name="psychology" size={20} className="text-primary" />
                  LLM 调用日志 · {filteredCalls.length} / {llmQuery.data?.length ?? 0}
                </CardTitle>
                <div className="flex items-center gap-stack-sm">
                  <Input
                    placeholder="搜索 task/mode/provider/model/error…"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    className="w-64"
                  />
                  <Select value={level} onValueChange={(v) => setLevel(v as LevelFilter)}>
                    <SelectTrigger className="w-32">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">全部级别</SelectItem>
                      <SelectItem value="info">info</SelectItem>
                      <SelectItem value="warn">warn</SelectItem>
                      <SelectItem value="error">error</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </CardHeader>
              <CardContent>
                {llmQuery.isLoading ? (
                  <Spinner label="加载日志…" />
                ) : filteredCalls.length === 0 ? (
                  <EmptyState
                    icon="inbox"
                    title="暂无符合条件的记录"
                    description="尝试关闭过滤条件，或等待新的 LLM 调用产生。"
                  />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left font-body-sm text-body-sm">
                      <thead className="font-label-caps text-label-caps text-outline">
                        <tr>
                          <th className="py-2 pr-3">时间</th>
                          <th className="py-2 pr-3">级别</th>
                          <th className="py-2 pr-3">任务</th>
                          <th className="py-2 pr-3">模式</th>
                          <th className="py-2 pr-3">Provider/Model</th>
                          <th className="py-2 pr-3">延迟</th>
                          <th className="py-2 pr-3">Tokens</th>
                          <th className="py-2 pr-3">标记</th>
                          <th className="py-2 pr-3">状态</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredCalls.map((c) => (
                          <tr
                            key={c.trace_id}
                            onClick={() => setActiveTrace(c)}
                            className={cn(
                              "border-t border-outline-variant/30 cursor-pointer",
                              "hover:bg-surface-container-high/40 transition-colors",
                            )}
                          >
                            <td className="py-2 pr-3 font-data-mono text-[11px] text-outline whitespace-nowrap">
                              {new Date(c.created_at).toLocaleTimeString("zh-CN")}
                            </td>
                            <td className="py-2 pr-3">
                              <LevelBadge level={traceLevel(c)} />
                            </td>
                            <td className="py-2 pr-3">
                              <Badge variant="outline">{taskShort(c.task_type)}</Badge>
                            </td>
                            <td className="py-2 pr-3 font-data-mono text-[11px] text-on-surface-variant">
                              {c.mode ?? "—"}
                            </td>
                            <td className="py-2 pr-3 font-data-mono text-[11px] text-on-surface-variant">
                              {c.provider_code ?? "?"} / {c.model_code ?? "?"}
                            </td>
                            <td className="py-2 pr-3 font-data-mono text-[11px] tabular-nums text-on-surface-variant">
                              {c.latency_ms != null ? `${c.latency_ms}ms` : "—"}
                            </td>
                            <td className="py-2 pr-3 font-data-mono text-[11px] tabular-nums text-on-surface-variant">
                              {c.total_tokens ?? "—"}
                            </td>
                            <td className="py-2 pr-3">
                              <div className="flex items-center gap-1">
                                {c.cache_hit && <Badge variant="success">cache</Badge>}
                                {c.fallback_used && <Badge variant="warning">fb</Badge>}
                              </div>
                            </td>
                            <td className="py-2 pr-3">
                              <Badge
                                variant={c.status === "success" ? "success" : "error"}
                              >
                                {c.status}
                              </Badge>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* === 场景错误 === */}
          <TabsContent value="scenario">
            <Card>
              <CardHeader>
                <CardTitle>
                  <IconSymbol name="error" size={20} className="text-error" />
                  场景配置错误 · {errQuery.data?.length ?? 0}
                </CardTitle>
              </CardHeader>
              <CardContent>
                {errQuery.isLoading ? (
                  <Spinner label="加载错误日志…" />
                ) : (errQuery.data ?? []).length === 0 ? (
                  <EmptyState
                    icon="check_circle"
                    title="无场景配置错误"
                    description="所有 validate / publish 检查都已通过。"
                  />
                ) : (
                  <ul className="space-y-stack-sm">
                    {(errQuery.data ?? []).map((err) => (
                      <li key={err.id}>
                        <button
                          type="button"
                          onClick={() => setActiveError(err)}
                          className="w-full text-left p-stack-md rounded border border-error/30 bg-error-container/10 hover:bg-error-container/20 transition-colors"
                        >
                          <div className="flex items-center gap-2">
                            <Badge variant="error">{err.code}</Badge>
                            {err.scenario_id && (
                              <span className="font-data-mono text-[11px] text-outline">
                                scenario {err.scenario_id.slice(0, 8)}…
                              </span>
                            )}
                            <span className="font-data-mono text-[11px] text-outline ml-auto">
                              {new Date(err.created_at).toLocaleString("zh-CN")}
                            </span>
                          </div>
                          {err.message && (
                            <div className="font-body-sm text-body-sm text-on-surface mt-1 line-clamp-2">
                              {err.message}
                            </div>
                          )}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* === 仿真指标 === */}
          <TabsContent value="metrics">
            <Card>
              <CardHeader>
                <CardTitle>
                  <IconSymbol name="speed" size={20} className="text-secondary-fixed" />
                  仿真各阶段指标
                </CardTitle>
                <div className="flex items-center gap-stack-sm">
                  <Input
                    placeholder="输入 run_id"
                    value={runIdInput}
                    onChange={(e) => setRunIdInput(e.target.value)}
                    className="w-72 font-data-mono text-[11px]"
                  />
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setMetricsRunId(runIdInput.trim() || null)}
                    disabled={!runIdInput.trim()}
                  >
                    <IconSymbol name="search" size={14} />
                    查询
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                {!metricsRunId ? (
                  <EmptyState
                    icon="speed"
                    title="请输入 run_id"
                    description="可在「项目工作台 → History Tab」中复制 run_id。"
                  />
                ) : metricsQuery.isLoading ? (
                  <Spinner label="加载指标…" />
                ) : metricsQuery.data ? (
                  <MetricsView m={metricsQuery.data} />
                ) : (
                  <EmptyState icon="error" title="未找到该 run_id 的指标" />
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      {/* === Trace 详情 === */}
      <Dialog open={!!activeTrace} onOpenChange={(o) => !o && setActiveTrace(null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>
              <IconSymbol name="psychology" size={18} className="mr-1.5 align-middle" />
              LLM 调用详情
            </DialogTitle>
          </DialogHeader>
          {activeTrace && (
            <div className="space-y-stack-md">
              <div className="grid grid-cols-2 gap-stack-md font-body-sm text-body-sm">
                <KV label="trace_id" value={activeTrace.trace_id} mono />
                <KV label="时间" value={new Date(activeTrace.created_at).toLocaleString("zh-CN")} />
                <KV label="task_type" value={activeTrace.task_type} />
                <KV label="mode" value={activeTrace.mode ?? "—"} />
                <KV label="provider" value={activeTrace.provider_code ?? "—"} />
                <KV label="model" value={activeTrace.model_code ?? "—"} />
                <KV label="latency" value={activeTrace.latency_ms != null ? `${activeTrace.latency_ms}ms` : "—"} />
                <KV
                  label="tokens"
                  value={
                    activeTrace.total_tokens != null
                      ? `total ${activeTrace.total_tokens} (prompt ${activeTrace.prompt_tokens ?? "?"}, completion ${activeTrace.completion_tokens ?? "?"})`
                      : "—"
                  }
                />
                <KV label="cache_hit" value={String(activeTrace.cache_hit ?? false)} />
                <KV label="fallback_used" value={String(activeTrace.fallback_used ?? false)} />
                <KV label="status" value={activeTrace.status} />
                <KV label="error_code" value={activeTrace.error_code ?? "—"} />
              </div>
              {activeTrace.error_message && (
                <div className="space-y-1">
                  <Label>error_message</Label>
                  <CodeBlock className="text-[12px] max-h-40">
                    {activeTrace.error_message}
                  </CodeBlock>
                </div>
              )}
              {activeTrace.meta_json && (
                <div className="space-y-1">
                  <Label>meta_json</Label>
                  <CodeBlock language="json" className="text-[11px] max-h-72">
                    {JSON.stringify(activeTrace.meta_json, null, 2)}
                  </CodeBlock>
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* === 场景错误详情 === */}
      <Dialog open={!!activeError} onOpenChange={(o) => !o && setActiveError(null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>
              <IconSymbol name="error" size={18} className="mr-1.5 align-middle text-error" />
              场景配置错误
            </DialogTitle>
          </DialogHeader>
          {activeError && (
            <div className="space-y-stack-md">
              <div className="grid grid-cols-2 gap-stack-md font-body-sm text-body-sm">
                <KV label="code" value={activeError.code} />
                <KV label="时间" value={new Date(activeError.created_at).toLocaleString("zh-CN")} />
                <KV label="scenario_id" value={activeError.scenario_id ?? "—"} mono />
              </div>
              {activeError.message && (
                <div className="space-y-1">
                  <Label>message</Label>
                  <CodeBlock className="text-[12px] max-h-40">{activeError.message}</CodeBlock>
                </div>
              )}
              {activeError.field_errors && Object.keys(activeError.field_errors).length > 0 && (
                <div className="space-y-1">
                  <Label>field_errors</Label>
                  <CodeBlock language="json" className="text-[11px] max-h-72">
                    {JSON.stringify(activeError.field_errors, null, 2)}
                  </CodeBlock>
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}

/* ============ helpers ============ */

function traceLevel(t: LlmCallTrace): "info" | "warn" | "error" {
  if (t.status !== "success") return "error";
  if (t.fallback_used) return "warn";
  return "info";
}

function taskShort(task: LlmTaskType): string {
  // 缩写常见任务类型，节省表格宽度
  const map: Record<string, string> = {
    extract: "extract",
    graph_judge: "g.judge",
    agent_init: "agent.init",
    dialogue: "dlg",
    simulation_decision: "sim.dec",
    simulation_plan: "sim.plan",
    simulation_reflection: "sim.rfx",
    report_builder: "rpt.bld",
    report_chat: "rpt.chat",
  };
  return map[task] ?? task;
}

function LevelBadge({ level }: { level: "info" | "warn" | "error" }) {
  if (level === "error") return <Badge variant="error">error</Badge>;
  if (level === "warn") return <Badge variant="warning">warn</Badge>;
  return <Badge variant="success">info</Badge>;
}

function KV({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div>
      <div className="font-label-caps text-label-caps text-outline">{label}</div>
      <div
        className={cn(
          "text-on-surface break-all",
          mono ? "font-data-mono text-[12px]" : "text-body-sm",
        )}
      >
        {value}
      </div>
    </div>
  );
}

/* ============ MetricsView ============ */

function MetricsView({ m }: { m: SimulationMetrics }) {
  const phases = [
    { key: "decision_ms", label: "Decision" },
    { key: "rule_ms", label: "Rule" },
    { key: "interaction_ms", label: "Interaction" },
    { key: "event_ms", label: "Event" },
    { key: "graph_judge_ms", label: "Graph Judge" },
    { key: "state_update_ms", label: "State Update" },
  ] as const;
  const total = phases.reduce(
    (acc, p) => acc + ((m[p.key as keyof SimulationMetrics] as number | undefined) ?? 0),
    0,
  );

  return (
    <div className="space-y-margin">
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-gutter">
        {phases.map((p) => {
          const v = (m[p.key as keyof SimulationMetrics] as number | undefined) ?? 0;
          const pct = total > 0 ? (v / total) * 100 : 0;
          return (
            <Card key={p.key}>
              <CardContent className="p-stack-md flex flex-col gap-1">
                <div className="font-label-caps text-[10px] uppercase tracking-widest text-outline">
                  {p.label}
                </div>
                <div className="font-data-mono text-h2 tabular-nums text-on-surface">
                  {v}
                  <span className="font-body-sm text-[12px] text-outline ml-1">ms</span>
                </div>
                <div className="font-data-mono text-[11px] text-outline">
                  {pct.toFixed(1)}%
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
      {m.graph_update_source_counts && (
        <div className="space-y-1">
          <Label>graph_update_source_counts</Label>
          <CodeBlock language="json" className="text-[11px] max-h-48">
            {JSON.stringify(m.graph_update_source_counts, null, 2)}
          </CodeBlock>
        </div>
      )}
      {m.fallback_counts && (
        <div className="space-y-1">
          <Label>fallback_counts</Label>
          <CodeBlock language="json" className="text-[11px] max-h-48">
            {JSON.stringify(m.fallback_counts, null, 2)}
          </CodeBlock>
        </div>
      )}
    </div>
  );
}
