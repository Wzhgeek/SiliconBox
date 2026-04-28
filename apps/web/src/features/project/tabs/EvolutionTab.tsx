import { useEffect, useMemo, useRef, useState } from "react";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  EmptyState,
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  Input,
  Label,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
  IconSymbol,
  Progress,
  CodeBlock,
  Spinner,
  useToast,
} from "@/components/ui";
import {
  simulations as simsApi,
  ApiError,
  type SimulationCreateRequest,
  type LlmMode,
  type SseEvent,
  type WorldStateItem,
  type TimelineEventItem,
} from "@/api";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";
import { cn } from "@/lib/utils";

/**
 * Evolution Tab — Phase 4c：流式仿真三栏式（设计稿 line 220-340）。
 *
 *   - 左栏 (col-3): System Stream — 时间戳 + 标签 + 文本
 *   - 中栏 (col-5): Timeline — 每个 round_completed 渲染为时间节点
 *   - 右栏 (col-4): Agent Inspector — 最近 decision_results
 *
 * 业务不变量（notes 5.6）：
 *   - 推荐使用 streamSimulation
 *   - round_completed.state.graph_snapshot 用于演化图谱（Phase 4c+ 可加叠图功能）
 *   - simulation_result 后才能拿到最终 run_id，用以创建报告
 */
export function EvolutionTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { projectId, project, agents, refresh } = ws;
  const { toast } = useToast();

  /* ===== 启动配置 ===== */
  const [showLaunch, setShowLaunch] = useState(false);

  /* ===== 流式状态 ===== */
  const [streaming, setStreaming] = useState(false);
  const [logs, setLogs] = useState<StreamLog[]>([]);
  const [rounds, setRounds] = useState<RoundEntry[]>([]);
  const [activeAgent, setActiveAgent] = useState<AgentInspectorData | null>(null);
  const [currentRound, setCurrentRound] = useState<number>(0);
  const [maxRoundsRunning, setMaxRoundsRunning] = useState<number>(0);
  const [resultRunId, setResultRunId] = useState<string | null>(null);
  const [stopReason, setStopReason] = useState<string | null>(null);
  const abortRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    return () => {
      if (abortRef.current) abortRef.current();
    };
  }, []);

  function startSimulation(payload: SimulationCreateRequest) {
    setShowLaunch(false);
    setStreaming(true);
    setLogs([log("SYS", "仿真开始…")]);
    setRounds([]);
    setActiveAgent(null);
    setCurrentRound(0);
    setMaxRoundsRunning(payload.max_rounds ?? 0);
    setResultRunId(null);
    setStopReason(null);

    abortRef.current = simsApi.streamSimulation(projectId, payload, {
      onEvent: (e: SseEvent) => handleEvent(e),
      onError: (err) => {
        setLogs((prev) => [
          ...prev,
          log("ERR", err instanceof ApiError ? err.message : String(err)),
        ]);
        setStreaming(false);
        toast({
          title: "仿真失败",
          description: err instanceof ApiError ? err.message : String(err),
          variant: "error",
        });
      },
      onEnd: () => {
        setStreaming(false);
        refresh(); // 仿真结束后全量刷新
      },
    });
  }

  function abortSimulation() {
    if (abortRef.current) {
      abortRef.current();
      abortRef.current = null;
    }
    setStreaming(false);
    setLogs((prev) => [...prev, log("SYS", "已中止")]);
  }

  function handleEvent(e: SseEvent) {
    const data = e.data as Record<string, unknown>;
    switch (e.event) {
      case "simulation_started":
        setLogs((prev) => [...prev, log("SIM", "仿真环境已就绪")]);
        break;
      case "round_started": {
        const n = (data.round_no as number) ?? 0;
        setCurrentRound(n);
        setLogs((prev) => [...prev, log("SIM", `Round ${n} commencing…`)]);
        break;
      }
      case "decision_results": {
        const decisions = (data.decisions as Record<string, unknown>[]) ?? [];
        for (const d of decisions) {
          const agentLabel = (d.agent_name as string) ?? (d.agent_id as string) ?? "agent";
          const action = (d.action as string) ?? d.action_type ?? "ACTION";
          setLogs((prev) => [
            ...prev,
            log("AGT", `[${shorten(agentLabel)}] ${String(action)}`),
          ]);
        }
        // 取最后一个作为 inspector 展示对象
        const last = decisions[decisions.length - 1];
        if (last) {
          setActiveAgent({
            agentLabel: (last.agent_name as string) ?? (last.agent_id as string) ?? "agent",
            roundNo: (data.round_no as number) ?? currentRound,
            payload: last,
          });
        }
        break;
      }
      case "round_completed": {
        const roundNo = (data.round_no as number) ?? currentRound;
        const state = (data.state as WorldStateItem) ?? null;
        const events = (data.events as TimelineEventItem[]) ?? [];
        const summary = (data.round_summary as Record<string, unknown>) ?? null;
        setRounds((prev) => [...prev, { roundNo, state, events, summary }]);
        const metric =
          summary && typeof summary.metric_delta === "number"
            ? `Δ ${summary.metric_delta as number > 0 ? "+" : ""}${summary.metric_delta as number}`
            : `${events.length} events`;
        setLogs((prev) => [...prev, log("OK", `Round ${roundNo} concluded · ${metric}`)]);
        break;
      }
      case "simulation_result": {
        const result = (data.result as Record<string, unknown>) ?? data;
        const runId = (result.run_id as string) ?? null;
        const reason = (result.stop_reason as string) ?? null;
        setResultRunId(runId);
        setStopReason(reason);
        setLogs((prev) => [
          ...prev,
          log("DONE", `仿真完成 · run_id=${runId ?? "-"} · stop=${reason ?? "-"}`),
        ]);
        if (runId) {
          toast({
            title: "仿真完成",
            description: reason ? `停止原因：${reason}` : `run_id=${runId.slice(0, 8)}…`,
            variant: "success",
          });
        }
        break;
      }
      case "error": {
        const detail = (data?.detail as string) ?? "仿真错误";
        setLogs((prev) => [...prev, log("ERR", detail)]);
        toast({ title: "仿真错误", description: detail, variant: "error" });
        setStreaming(false);
        break;
      }
      case "end":
        // SSE 终止由 onEnd 处理
        break;
      default:
        setLogs((prev) => [
          ...prev,
          log(e.event.toUpperCase().slice(0, 5), JSON.stringify(data).slice(0, 80)),
        ]);
    }
  }

  const progressValue = useMemo(() => {
    if (!streaming || maxRoundsRunning === 0) return 0;
    return Math.min(100, (currentRound / maxRoundsRunning) * 100);
  }, [streaming, currentRound, maxRoundsRunning]);

  const noAgents = (agents.length === 0);

  if (!streaming && rounds.length === 0 && !resultRunId) {
    return (
      <>
        <Card>
          <CardContent>
            <EmptyState
              icon="play_circle"
              title="尚未启动仿真"
              description={
                noAgents
                  ? "请先到 Agents Tab 初始化角色集；仿真前必须有 Agent。"
                  : "点击下方按钮启动一次流式仿真，本面板将以三栏布局实时展示日志、轮次时间线与 Agent 决策。"
              }
              action={
                <Button onClick={() => setShowLaunch(true)} disabled={noAgents}>
                  <IconSymbol name="play_arrow" size={16} />
                  启动仿真
                </Button>
              }
            />
          </CardContent>
        </Card>
        <SimulationLaunchDialog
          open={showLaunch}
          onOpenChange={setShowLaunch}
          onSubmit={startSimulation}
          defaultRunName={defaultRunName(project?.name)}
        />
      </>
    );
  }

  return (
    <>
      {/* Header */}
      <Card className="mb-margin">
        <CardHeader>
          <CardTitle>
            <IconSymbol name="trending_up" size={20} className="text-primary" />
            Evolution
            {streaming ? (
              <Badge variant="primary" className="ml-2 animate-pulse">
                <span className="w-1.5 h-1.5 rounded-full bg-secondary-fixed mr-1" />
                LIVE
              </Badge>
            ) : resultRunId ? (
              <Badge variant="success" className="ml-2">已完成</Badge>
            ) : null}
          </CardTitle>
          <div className="flex items-center gap-stack-sm">
            {streaming ? (
              <Button variant="destructive" size="sm" onClick={abortSimulation}>
                <IconSymbol name="stop" size={14} />
                中止
              </Button>
            ) : (
              <Button variant="primary" size="sm" onClick={() => setShowLaunch(true)} disabled={noAgents}>
                <IconSymbol name="play_arrow" size={14} />
                {rounds.length > 0 ? "再次启动" : "启动仿真"}
              </Button>
            )}
          </div>
        </CardHeader>
        <CardContent className="p-stack-md flex items-center gap-stack-md">
          <div className="font-data-mono text-data-mono text-on-surface-variant">
            Round {currentRound}/{maxRoundsRunning || "—"}
          </div>
          <Progress value={progressValue} className="flex-1" />
          {stopReason && (
            <Badge variant="warning">
              <IconSymbol name="info" size={12} className="mr-1" />
              {stopReason}
            </Badge>
          )}
        </CardContent>
      </Card>

      {/* 三栏 */}
      <div className="grid grid-cols-12 gap-gutter">
        {/* 左：System Stream */}
        <Card className="col-span-12 lg:col-span-3 min-h-[480px] flex flex-col">
          <CardHeader>
            <CardTitle>
              <IconSymbol name="terminal" size={16} className="text-primary-fixed-dim" />
              System Stream
            </CardTitle>
            {streaming && (
              <span className="font-label-caps text-[11px] text-secondary-fixed flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-secondary-fixed animate-pulse" />
                LIVE
              </span>
            )}
          </CardHeader>
          <CardContent className="flex-1 p-stack-sm bg-[#0a0c10] overflow-y-auto">
            <pre className="font-data-mono text-[12px] leading-relaxed text-on-surface-variant whitespace-pre-wrap break-all">
{logs.length === 0
  ? "等待事件…"
  : logs.map((l) => `[${formatTime(l.ts)}] [${l.tag.padEnd(5)}] ${l.text}`).join("\n")}
            </pre>
          </CardContent>
        </Card>

        {/* 中：Timeline */}
        <Card className="col-span-12 lg:col-span-5 min-h-[480px] flex flex-col">
          <CardHeader>
            <CardTitle>
              <IconSymbol name="timeline" size={16} className="text-primary" />
              Simulation Timeline · {rounds.length} 轮
            </CardTitle>
          </CardHeader>
          <CardContent className="flex-1 p-margin overflow-y-auto bg-surface-container-lowest/50">
            {rounds.length === 0 ? (
              <div className="font-body-sm text-body-sm text-outline italic">
                {streaming ? "等待 round_completed…" : "暂无轮次"}
              </div>
            ) : (
              <ol className="relative space-y-stack-md">
                <span
                  aria-hidden
                  className="absolute left-1/2 top-0 bottom-0 w-px bg-outline-variant/30 -translate-x-1/2"
                />
                {rounds.map((r, idx) => (
                  <li key={r.roundNo} className="relative w-full flex justify-center">
                    <span
                      aria-hidden
                      className={cn(
                        "absolute left-1/2 top-3 w-3 h-3 rounded-full border-2 border-surface-container-lowest -translate-x-1/2 z-10",
                        idx === rounds.length - 1
                          ? "bg-secondary-fixed shadow-[0_0_10px_rgba(78,222,163,0.5)]"
                          : "bg-primary",
                      )}
                    />
                    <div
                      className={cn(
                        "w-1/2",
                        idx % 2 === 0 ? "pr-stack-md text-right" : "pl-stack-md ml-auto text-left",
                      )}
                    >
                      <div className="bg-surface-container border border-outline-variant/30 p-stack-sm rounded shadow-sm inline-block max-w-full">
                        <div className="font-data-mono text-[11px] text-outline">
                          Round {r.roundNo}
                        </div>
                        <div className="font-body-sm text-body-sm text-on-surface mt-1">
                          {r.events.length} events
                          {r.state?.is_checkpoint && (
                            <Badge variant="primary" className="ml-1.5">
                              checkpoint
                            </Badge>
                          )}
                        </div>
                        {r.summary && typeof r.summary.metric_delta === "number" && (
                          <div className="font-data-mono text-[11px] text-secondary mt-1">
                            Δ {(r.summary.metric_delta as number) > 0 ? "+" : ""}
                            {(r.summary.metric_delta as number).toFixed(2)}
                          </div>
                        )}
                        {r.summary && typeof r.summary.narrative === "string" && (
                          <div className="font-body-sm text-[11px] text-on-surface-variant mt-1 line-clamp-3">
                            {r.summary.narrative as string}
                          </div>
                        )}
                      </div>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </CardContent>
        </Card>

        {/* 右：Agent Inspector */}
        <Card className="col-span-12 lg:col-span-4 min-h-[480px] flex flex-col">
          <CardHeader>
            <CardTitle>
              <IconSymbol name="smart_toy" size={16} className="text-secondary-fixed" />
              Agent Inspector
            </CardTitle>
            {activeAgent && <Badge variant="primary">{shorten(activeAgent.agentLabel)}</Badge>}
          </CardHeader>
          <CardContent className="flex-1 p-stack-md overflow-y-auto space-y-stack-md">
            {!activeAgent ? (
              <div className="font-body-sm text-body-sm text-outline italic">
                等待 decision_results 事件…
              </div>
            ) : (
              <>
                <div className="border-l-2 border-primary pl-stack-md">
                  <div className="font-label-caps text-[11px] uppercase tracking-widest text-primary mb-1">
                    Round {activeAgent.roundNo}
                  </div>
                  <div className="font-h2 text-body-md text-on-surface">
                    {String(
                      (activeAgent.payload.action as string) ??
                        (activeAgent.payload.action_type as string) ??
                        "(无动作)",
                    )}
                  </div>
                </div>
                {typeof activeAgent.payload.reasoning === "string" && (
                  <div className="border-l-2 border-tertiary pl-stack-md">
                    <div className="font-label-caps text-[11px] uppercase tracking-widest text-tertiary mb-1">
                      Reasoning
                    </div>
                    <p className="font-body-sm text-[12px] text-on-surface-variant whitespace-pre-wrap">
                      {activeAgent.payload.reasoning as string}
                    </p>
                  </div>
                )}
                <CodeBlock language="json" className="text-[11px] max-h-72">
                  {JSON.stringify(activeAgent.payload, null, 2)}
                </CodeBlock>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <SimulationLaunchDialog
        open={showLaunch}
        onOpenChange={setShowLaunch}
        onSubmit={startSimulation}
        defaultRunName={defaultRunName(project?.name)}
      />
    </>
  );
}

/* ============ SimulationLaunchDialog ============ */

function SimulationLaunchDialog({
  open,
  onOpenChange,
  onSubmit,
  defaultRunName,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onSubmit: (p: SimulationCreateRequest) => void;
  defaultRunName: string;
}) {
  const [runName, setRunName] = useState(defaultRunName);
  const [maxRounds, setMaxRounds] = useState(3);
  const [mode, setMode] = useState<LlmMode>("balanced");

  // 当 dialog 打开时刷新 run name 默认值
  useEffect(() => {
    if (open) setRunName(defaultRunName);
  }, [open, defaultRunName]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="play_arrow" size={18} className="mr-1.5 align-middle" />
            启动流式仿真
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-stack-md">
          <div className="space-y-1">
            <Label>Run 名称</Label>
            <Input value={runName} onChange={(e) => setRunName(e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-stack-md">
            <div className="space-y-1">
              <Label>最大轮次</Label>
              <Input
                type="number"
                min={1}
                max={50}
                value={maxRounds}
                onChange={(e) => setMaxRounds(Math.max(1, Math.min(50, Number(e.target.value) || 1)))}
              />
            </div>
            <div className="space-y-1">
              <Label>LLM 模式</Label>
              <Select value={mode} onValueChange={(v) => setMode(v as LlmMode)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="fast">fast</SelectItem>
                  <SelectItem value="balanced">balanced</SelectItem>
                  <SelectItem value="deep">deep</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button
            onClick={() =>
              onSubmit({
                run_name: runName.trim() || defaultRunName,
                max_rounds: maxRounds,
                mode,
              })
            }
          >
            <IconSymbol name="play_arrow" size={14} />
            启动
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ helpers ============ */

interface StreamLog {
  ts: number;
  tag: string;
  text: string;
}

interface RoundEntry {
  roundNo: number;
  state: WorldStateItem | null;
  events: TimelineEventItem[];
  summary: Record<string, unknown> | null;
}

interface AgentInspectorData {
  agentLabel: string;
  roundNo: number;
  payload: Record<string, unknown>;
}

function log(tag: string, text: string): StreamLog {
  return { ts: Date.now(), tag, text };
}

function formatTime(ts: number): string {
  return new Date(ts).toTimeString().slice(0, 8);
}

function shorten(s: string, n = 16): string {
  return s.length > n ? `${s.slice(0, n)}…` : s;
}

function defaultRunName(projectName?: string): string {
  const ts = new Date().toISOString().slice(11, 16); // HH:mm
  const base = projectName ? projectName.slice(0, 10) : "run";
  return `${base}_${ts}`;
}

// 在不依赖外部 Spinner 类型的情况下保留 Spinner import 为占位（lint 友好）
void Spinner;
