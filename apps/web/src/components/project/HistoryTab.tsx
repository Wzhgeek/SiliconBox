import { Suspense, lazy, useRef, useEffect } from "react";
import { Bot, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn, formatDate, pct, truncateText } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { GraphViewFallback, AgentBehaviorExpandable, formatEdgeDisplay } from "./utils";
import { ResizablePanelGroup, ResizablePanel, ResizableHandle } from "@/components/ui/resizable";
import type { PanelImperativeHandle } from "react-resizable-panels";
import type { SimulationRun, SimulationDetailResponse, GraphData } from "@/lib/api";
import type { EvolutionEntry } from "./constants";

const GraphView = lazy(() => import("@/components/GraphView"));

interface HistoryTabProps {
  simulationRuns: SimulationRun[];
  simulation: SimulationDetailResponse | null;
  runId: string | null;
  roundNos: number[];
  selectedRound: number | null;
  replayRound: number | null;
  replayGraph: GraphData | null;
  replayPlaying: boolean;
  simView: "new" | "view" | "replay";
  replayEntries: EvolutionEntry[];
  replayLoading: boolean;
  replayCurrentRound: number | null;
  historyEditingId: string | null;
  historyEditingName: string;
  onSetHistoryEditingId: (v: string | null) => void;
  onSetHistoryEditingName: (v: string) => void;
  onSetReplayRound: (v: number | null) => void;
  onSetSelectedRound: (v: number | null) => void;
  onSetReplayCurrentRound: (v: number | null) => void;
  onSetSimView: (v: "new" | "view" | "replay") => void;
  onSetReplayPlaying: (v: boolean) => void;
  onOpenHistoryRun: (rid: string) => Promise<void>;
  onReplay: (rid: string) => Promise<void>;
  onDeleteRun: (rid: string) => Promise<void>;
  onRenameRun: (rid: string) => Promise<void>;
  onReplayPlay: () => Promise<void>;
  pid: string;
}

export function HistoryTab({
  simulationRuns, simulation, runId, roundNos, selectedRound, replayRound, replayGraph,
  replayPlaying, simView, replayEntries, replayLoading, replayCurrentRound,
  historyEditingId, historyEditingName,
  onSetHistoryEditingId, onSetHistoryEditingName, onSetReplayRound, onSetSelectedRound,
  onSetReplayCurrentRound, onSetSimView, onSetReplayPlaying,
  onOpenHistoryRun, onReplay, onDeleteRun, onRenameRun, onReplayPlay,
}: HistoryTabProps) {
  const rightPanelRef = useRef<PanelImperativeHandle>(null);
  const lastCollapsedRef = useRef<boolean | null>(null);

  useEffect(() => {
    const panel = rightPanelRef.current;
    if (!panel) return;
    if (simView === "view") {
      panel.collapse();
    } else {
      panel.expand();
    }
  }, [simView]);

  return (
    <div className="flex flex-col min-h-0 overflow-hidden h-[calc(100dvh-8.5rem)] max-h-[calc(100dvh-8.5rem)] min-h-[480px]">
      <div className="flex-1 min-h-0 flex gap-3">
        {/* 左侧：主世界线 */}
        <div className="w-[240px] shrink-0 min-w-0 min-h-0 flex flex-col overflow-hidden rounded-xl border border-border bg-card">
          <div className="px-3 py-2.5 border-b border-border flex items-center justify-between gap-2 shrink-0">
            <div className="text-sm font-semibold">主世界线</div>
            <Badge variant="secondary" className="text-[10px]">{simulationRuns.length} 条</Badge>
          </div>
          <div className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden pr-1">
            <div className="p-2 space-y-2">
              {simulationRuns.map((r) => (
                <div key={r.id}
                  className={cn("rounded-lg border px-2.5 py-2 transition-colors", String(r.id) === String(runId) ? "border-emerald-500/40 bg-emerald-500/5" : "border-border hover:bg-secondary")}
                >
                  <div className="flex items-start justify-between gap-2">
                    <button type="button" onClick={() => void onOpenHistoryRun(String(r.id))} className="min-w-0 text-left flex-1">
                      <div className="text-xs font-medium truncate">{r.run_name}</div>
                      <div className="text-[10px] text-muted-foreground mt-0.5 flex items-center justify-between gap-2">
                        <span className="truncate">{r.status}</span>
                        <span className="shrink-0">{r.created_at ? formatDate(r.created_at) : "—"}</span>
                      </div>
                    </button>
                    <div className="shrink-0 flex flex-col items-end gap-1">
                      <div className="text-[10px] text-muted-foreground font-mono">{r.current_round}/{r.max_rounds}</div>
                      <div className="flex flex-wrap items-center justify-end gap-1">
                        <Button size="sm" className="h-7 text-[11px] px-2" onClick={() => void onReplay(String(r.id))} disabled={replayLoading}>回放</Button>
                        <Button size="sm" variant="outline" className="h-7 text-[11px] px-2" onClick={() => { onSetHistoryEditingId(String(r.id)); onSetHistoryEditingName(r.run_name); }}>改名</Button>
                        <Button size="sm" variant="destructive" className="h-7 text-[11px] px-2" onClick={() => void onDeleteRun(String(r.id))}>删除</Button>
                      </div>
                    </div>
                  </div>
                  {historyEditingId === String(r.id) && (
                    <div className="mt-2 flex flex-col gap-2 sm:flex-row sm:items-center">
                      <Input value={historyEditingName} onChange={(e) => onSetHistoryEditingName(e.target.value)} className="h-8 text-xs" />
                      <Button size="sm" variant="outline" className="h-8" onClick={() => void onRenameRun(String(r.id))}>保存</Button>
                      <Button size="sm" variant="ghost" className="h-8" onClick={() => { onSetHistoryEditingId(null); onSetHistoryEditingName(""); }}>取消</Button>
                    </div>
                  )}
                </div>
              ))}
              {simulationRuns.length === 0 && (
                <div className="text-xs text-muted-foreground text-center py-10">暂无历史记录</div>
              )}
            </div>
          </div>
        </div>

        {/* 右侧区域：未选择时占位，否则使用可拖拽面板 */}
        {!simulation ? (
          <div className="flex-1 flex items-center justify-center rounded-xl border border-border bg-card">
            <div className="text-xs text-muted-foreground py-10 text-center">请选择左侧历史记录</div>
          </div>
        ) : (
          <ResizablePanelGroup direction="horizontal" className="flex-1 min-w-0 rounded-xl border border-border bg-card overflow-hidden">
            <ResizablePanel defaultSize={65} minSize={30}>
              <div className="h-full flex flex-col">
                <div className="px-3 py-2.5 border-b border-border flex items-center justify-between gap-2 shrink-0">
                  <div className="min-w-0">
                    <div className="text-sm font-semibold truncate">{simulation?.run?.run_name}</div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Button size="sm" className="h-8" variant={simView === "view" ? "default" : "outline"} onClick={() => onSetSimView("view")} disabled={!runId}>查看</Button>
                    <Button size="sm" className="h-8" variant={simView === "replay" ? "default" : "outline"} onClick={() => onSetSimView("replay")} disabled={!runId}>回放</Button>
                  </div>
                </div>

                <div className="shrink-0 flex flex-wrap items-end gap-2 px-3 py-2 border-b border-border bg-muted/20">
                  <div className="flex-1 min-w-[180px]">
                    <div className="text-[10px] uppercase tracking-wider text-muted-foreground mb-1">轮数</div>
                    <div className="flex flex-wrap gap-1">
                      {roundNos.map((r) => (
                        <button key={r} type="button" onClick={() => { onSetReplayRound(r); onSetSelectedRound(r); onSetReplayCurrentRound(r); }}
                          className={cn("px-2 py-0.5 rounded-md text-xs border transition-colors font-mono",
                            (replayRound === r || selectedRound === r) ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-200" : "border-border bg-background text-muted-foreground hover:text-foreground"
                          )}
                        >{r}</button>
                      ))}
                    </div>
                  </div>
                  {simView === "view" && roundNos.length > 0 && (
                    <div className="flex items-center gap-1.5 pb-0.5 text-[11px] font-mono whitespace-nowrap">
                      <span className="text-muted-foreground">当前轮</span>
                      <span className="text-emerald-600 dark:text-emerald-400 font-semibold text-[13px]">
                        {selectedRound ?? replayRound ?? "—"}
                      </span>
                      <span className="text-muted-foreground/70">/ {roundNos.length}</span>
                    </div>
                  )}
                  {simView === "replay" && (
                    <div className="flex flex-wrap items-center gap-2 pb-0.5">
                      <Button size="sm" className="h-8" variant="outline" onClick={() => onSetReplayPlaying(false)} disabled={!replayPlaying}>暂停</Button>
                      <Button size="sm" className="h-8" onClick={() => void onReplayPlay()} disabled={replayPlaying || roundNos.length === 0}>播放</Button>
                      <span className="text-[11px] text-muted-foreground whitespace-nowrap">当前轮：{replayCurrentRound ?? replayRound ?? "—"}</span>
                    </div>
                  )}
                </div>

                <div className="flex-1 min-h-0 p-3 bg-background isolate">
                  <div className="h-full w-full rounded-lg border border-border overflow-hidden bg-card relative">
                    <Suspense fallback={<GraphViewFallback compact />}>
                      <GraphView
                        graph={replayGraph}
                        compact
                        layoutKey={`${runId ?? ""}:${replayRound ?? "—"}`}
                      />
                    </Suspense>
                  </div>
                </div>
              </div>
            </ResizablePanel>

            <ResizableHandle withHandle />

            <ResizablePanel
              panelRef={rightPanelRef}
              defaultSize={35}
              minSize={15}
              collapsible
              collapsedSize={0}
              onResize={() => {
                const collapsed = rightPanelRef.current?.isCollapsed();
                if (collapsed == null || lastCollapsedRef.current === collapsed) return;
                const changed = lastCollapsedRef.current !== null;
                lastCollapsedRef.current = collapsed;
                // ResizeObserver also fires during mount; only an actual
                // collapse/expand transition should switch the view.
                if (!changed) return;
                onSetSimView(collapsed ? "view" : "replay");
              }}
            >
              <div className="h-full flex flex-col">
                <div className="px-3 py-2.5 border-b border-border flex items-center justify-between gap-2 shrink-0">
                  <div className="text-sm font-semibold flex items-center gap-2">
                    <Bot className="w-4 h-4 text-emerald-500" />逐轮面板
                  </div>
                  {replayLoading && (
                    <span className="text-xs text-muted-foreground flex items-center gap-2">
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />构建中...
                    </span>
                  )}
                </div>
                <div className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden">
                  <div className="p-3 space-y-2 pb-8">
                    {replayEntries.map((entry) => (
                      <details key={entry.round_no} id={`replay-round-${entry.round_no}`} open={entry.round_no === replayCurrentRound}
                        className={cn("rounded-xl border bg-card p-3", entry.round_no === replayCurrentRound ? "border-emerald-500/40" : "border-border")}
                      >
                        <summary className="cursor-pointer flex items-center justify-between gap-3">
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
                                          <span className="truncate">{formatEdgeDisplay(e, {})}</span>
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
                </div>
              </div>
            </ResizablePanel>
          </ResizablePanelGroup>
        )}
      </div>
    </div>
  );
}
