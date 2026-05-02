import { Suspense, lazy } from "react";
import { GitBranch, Bot, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn, formatDate } from "@/lib/utils";
import { GraphViewFallback, AgentBehaviorExpandable } from "./utils";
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
  onRefreshSimulations: () => void;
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
  onRefreshSimulations, onOpenHistoryRun, onReplay, onDeleteRun, onRenameRun, onReplayPlay,
}: HistoryTabProps) {
  return (
    <div className="flex flex-col min-h-0 overflow-hidden h-[calc(100dvh-8.5rem)] max-h-[calc(100dvh-8.5rem)] min-h-[480px]">
      <div className="flex items-center justify-between gap-3 shrink-0 mb-3">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <GitBranch className="w-5 h-5 text-emerald-500" />历史与回放
        </h2>
        <Button variant="outline" size="sm" onClick={onRefreshSimulations}>刷新</Button>
      </div>

      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[minmax(200px,240px)_1fr] gap-3">
        <div className="min-w-0 min-h-0 flex flex-col overflow-hidden rounded-xl border border-border bg-card">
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

        <div className="min-w-0 min-h-0 flex flex-col overflow-hidden rounded-xl border border-border bg-card">
          <div className="px-3 py-2.5 border-b border-border flex items-center justify-between gap-2 shrink-0">
            <div className="min-w-0">
              <div className="text-sm font-semibold truncate">{simulation?.run?.run_name || "未选择历史记录"}</div>
              <div className="text-[11px] text-muted-foreground font-mono truncate">{runId ? `run_id: ${runId}` : "左侧选择记录；查看=静态轮次，回放=逐轮面板"}</div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <Button size="sm" className="h-8" variant={simView === "view" ? "default" : "outline"} onClick={() => onSetSimView("view")} disabled={!runId}>查看</Button>
              <Button size="sm" className="h-8" variant={simView === "replay" ? "default" : "outline"} onClick={() => onSetSimView("replay")} disabled={!runId}>回放</Button>
            </div>
          </div>

          <div className="flex-1 min-h-0 flex flex-col overflow-hidden">
            {!simulation ? (
              <div className="text-xs text-muted-foreground py-10 text-center">请选择左侧历史记录</div>
            ) : (
              <>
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

                {/* 图谱：view 模式吃满剩余空间（避免下方大片空白）；replay 模式保持固定高度，为下方逐轮面板让位 */}
                <div
                  className={cn(
                    "px-3 py-2 bg-background isolate",
                    simView === "replay"
                      ? "shrink-0 h-[320px] sm:h-[360px] border-b border-border"
                      : "flex-1 min-h-0",
                  )}
                >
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

                {simView === "replay" && (
                  <div className="flex-1 min-h-0 flex flex-col overflow-hidden bg-muted/10">
                    <div className="px-3 py-2 border-b border-border flex items-center justify-between gap-2 shrink-0">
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
                              <span className="font-mono text-sm">Round {entry.round_no}</span>
                              <span className="text-xs text-muted-foreground">+{entry.nodesAdded.length} 节点 · +{entry.edgesAdded.length} 关系</span>
                            </summary>
                            <div className="mt-3 space-y-3">
                              {entry.agentBehaviors.length > 0 && (
                                <div className="space-y-2">
                                  {entry.agentBehaviors.map((ab) => (<AgentBehaviorExpandable key={ab.agentId} ab={ab} />))}
                                </div>
                              )}
                            </div>
                          </details>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
