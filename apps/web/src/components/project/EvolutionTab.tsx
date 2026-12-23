import { Suspense, lazy } from "react";
import { Bot, BarChart3, Loader2, Activity } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { cn, pct, truncateText, truncateMiddle } from "@/lib/utils";
import { GraphViewFallback, AgentBehaviorExpandable, formatEdgeDisplay } from "./utils";
import type { GraphData, LLMMode } from "@/lib/api";
import type { StepKey, StepState, EvolutionEntry } from "./constants";
import { MODE_OPTIONS } from "./constants";

const GraphView = lazy(() => import("@/components/GraphView"));

interface EvolutionTabProps {
  evolutionGraph: GraphData | null;
  evolutionEntries: EvolutionEntry[];
  evolutionRunning: boolean;
  evolutionCurrentRound: number | null;
  steps: Record<StepKey, StepState>;
  simMode: LLMMode;
  graphNodeLabelById: Record<string, string>;
  evoGraphRepaintKey: number;
  /** 传给图谱：随 run / 轮次变化，避免切换轮次后沿用旧坐标产生「孤立点」假象 */
  graphLayoutKey: string;
  onTapNode: (node: { id: string; type: string; label: string }) => void;
  onSelectRound: (roundNo: number) => void;
  onGoCreateReport: () => void;
}

export function EvolutionTab({
  evolutionGraph, evolutionEntries, evolutionRunning, evolutionCurrentRound,
  steps, simMode, graphNodeLabelById, evoGraphRepaintKey, graphLayoutKey,
  onTapNode, onSelectRound, onGoCreateReport,
}: EvolutionTabProps) {
  const roundCount = evolutionEntries.filter((entry) => entry.kind === "round").length;
  if (!evolutionRunning && evolutionGraph == null && evolutionEntries.length === 0 && steps.simulate.status !== "loading") {
    return (
      <div className="rounded-xl border border-dashed border-border bg-muted/20 px-6 py-16 text-center text-sm text-muted-foreground">
        在「角色管理」中配置论述与轮数并点击「开始模拟」，将自动进入本页展示左侧图谱迭代与右侧 Agent 过程。
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <Activity className="w-5 h-5 text-emerald-500" />实时图谱演化
          </h2>
          <div className="text-xs text-muted-foreground">
            先展示初始化图谱，再按第 1 轮、第 2 轮持续刷新；当前仿真模式为 {MODE_OPTIONS.find((opt) => opt.value === simMode)?.label}。
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 justify-end">
          {steps.simulate.status === "done" && (
            <Button type="button" size="sm" onClick={onGoCreateReport} className="h-8 bg-emerald-600 text-white hover:bg-emerald-500">
              <BarChart3 className="w-4 h-4" />去生成报告
            </Button>
          )}
          <Badge variant="outline" className="text-[11px]">初始化图谱已加载</Badge>
          <Badge className="bg-emerald-500/20 text-emerald-400 border-0">
            {evolutionRunning || steps.simulate.status === "loading" ? "运行中" : "已完成"} · {evolutionCurrentRound === 0 ? "初始化阶段" : `第 ${evolutionCurrentRound ?? "—"} 轮`}
          </Badge>
        </div>
      </div>

      {steps.simulate.status === "loading" && evolutionGraph == null && evolutionEntries.length === 0 && (
        <div className="flex items-center gap-2 text-sm text-muted-foreground rounded-lg border border-border bg-muted/30 px-4 py-3">
          <Loader2 className="w-4 h-4 animate-spin text-emerald-500" />
          {steps.simulate.message || "正在准备仿真或拉取第一轮图谱…"}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1.25fr)_minmax(340px,460px)] gap-6">
        <div className="min-w-0">
          <div className="h-[clamp(460px,calc(100dvh-240px),860px)]">
            <Suspense fallback={<GraphViewFallback />}>
              <GraphView
                graph={evolutionGraph}
                onTapNode={onTapNode}
                repaintKey={evoGraphRepaintKey}
                layoutKey={graphLayoutKey}
                staggerMs={evolutionRunning ? 120 : 0}
              />
            </Suspense>
          </div>
        </div>

        <div className="min-w-0">
          <div className="flex items-center justify-between gap-3 mb-3">
            <div className="text-sm font-semibold flex items-center gap-2">
              <Bot className="w-4 h-4 text-emerald-500" />过程面板
            </div>
            <div className="text-xs text-muted-foreground font-mono">{roundCount} 轮</div>
          </div>

          <div className="h-[clamp(460px,calc(100dvh-240px),860px)] overflow-y-auto pr-1">
            {evolutionEntries.length === 0 ? (
              <div className="text-xs text-muted-foreground py-10 text-center">等待第一轮图谱与 agent 行为生成...</div>
            ) : (
              <div className="space-y-2">
                {evolutionEntries.map((entry) => (
                  <details key={entry.round_no} open={entry.round_no === evolutionCurrentRound}
                    className={cn(
                      "rounded-xl border bg-card p-3 transition-colors",
                      entry.round_no === evolutionCurrentRound
                        ? "border-emerald-500/60 ring-1 ring-emerald-500/30"
                        : "border-border hover:border-emerald-500/30",
                    )}
                  >
                    <summary
                      className="cursor-pointer flex items-center justify-between gap-3"
                      onClick={() => onSelectRound(entry.round_no)}
                    >
                      <span className="font-mono text-sm">{entry.kind === "initial" ? (entry.title || "初始化图谱") : `Round ${entry.round_no}`}</span>
                      <span className="text-xs text-muted-foreground">
                        {entry.kind === "initial" ? "基线世界状态" : `${entry.events.length} 事件 · +${entry.nodesAdded.length} 节点 · +${entry.edgesAdded.length} 关系`}
                      </span>
                    </summary>

                    <div className="mt-3 space-y-3">
                      {entry.summary && (
                        <div className="rounded-lg border border-border/80 bg-muted/30 px-3 py-2 text-xs text-muted-foreground leading-relaxed">{entry.summary}</div>
                      )}

                      {entry.events.length > 0 && (
                        <div>
                          <div className="text-xs uppercase tracking-wider text-muted-foreground mb-2">事件</div>
                          <div className="space-y-2">
                            {entry.events.map((ev, idx) => {
                              const evRecord = ev as unknown as Record<string, unknown>;
                              const evCode = typeof evRecord.event_code === "string" ? evRecord.event_code : "";
                              const key = ev.id || evCode || `ev-${idx}`;
                              return (
                              <Card key={key}><CardContent className="p-3">
                                <div className="flex items-start justify-between gap-3">
                                  <div className="min-w-0">
                                    <div className="text-sm font-medium">{ev.title}</div>
                                    {ev.description && <div className="text-xs text-muted-foreground mt-1">{ev.description}</div>}
                                  </div>
                                  {ev.importance_score != null && (
                                    <span className="text-[10px] text-muted-foreground font-mono shrink-0">{pct(ev.importance_score)}</span>
                                  )}
                                </div>
                              </CardContent></Card>
                              );
                            })}
                          </div>
                        </div>
                      )}

                      {entry.agentBehaviors.length > 0 && (
                        <div>
                          <div className="text-xs uppercase tracking-wider text-muted-foreground mb-2">Agent（按轮次展开 · 行为 / 认知 / 全文）</div>
                          <div className="space-y-2">
                            {entry.agentBehaviors.map((ab) => (<AgentBehaviorExpandable key={ab.agentId} ab={ab} />))}
                          </div>
                        </div>
                      )}

                      {(entry.nodesAdded.length > 0 || entry.edgesAdded.length > 0) && (
                        <div>
                          <div className="text-xs uppercase tracking-wider text-muted-foreground mb-2">新增图谱</div>
                          <details open>
                            <summary className="cursor-pointer text-xs text-muted-foreground">
                              节点 {entry.nodesAdded.length} / 关系 {entry.edgesAdded.length}
                            </summary>
                            <div className="mt-2 space-y-2">
                              {entry.nodesAdded.length > 0 && (
                                <div className="space-y-1">
                                  <div className="text-[11px] text-muted-foreground">节点（最多显示 30 个）</div>
                                  {entry.nodesAdded.slice(0, 30).map((n) => (
                                    <div key={n.id} className="text-[11px] text-muted-foreground flex items-center gap-2">
                                      <Badge variant="outline" className="text-[10px] px-1.5 py-0 h-5 shrink-0">{truncateText(n.type, 12)}</Badge>
                                      <span className="truncate">{truncateText(n.label || n.id, 30)}</span>
                                      <span className="font-mono text-[10px] text-muted-foreground/70">{truncateMiddle(n.id, 6, 4)}</span>
                                    </div>
                                  ))}
                                  {entry.nodesAdded.length > 30 && <div className="text-xs text-muted-foreground">...已省略 {entry.nodesAdded.length - 30} 个节点</div>}
                                </div>
                              )}
                              {entry.edgesAdded.length > 0 && (
                                <div className="space-y-1">
                                  <div className="text-[11px] text-muted-foreground">关系（最多显示 30 条）</div>
                                  {entry.edgesAdded.slice(0, 30).map((e) => (
                                    <div key={e.id} className="text-[11px] text-muted-foreground flex items-center gap-2">
                                      <Badge variant="outline" className="text-[10px] px-1.5 py-0 h-5 shrink-0">{truncateText(e.type, 16)}</Badge>
                                      <span className="truncate">{formatEdgeDisplay(e, graphNodeLabelById)}</span>
                                    </div>
                                  ))}
                                  {entry.edgesAdded.length > 30 && <div className="text-xs text-muted-foreground">...已省略 {entry.edgesAdded.length - 30} 条关系</div>}
                                </div>
                              )}
                            </div>
                          </details>
                        </div>
                      )}
                    </div>
                  </details>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
