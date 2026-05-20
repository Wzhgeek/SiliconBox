"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import { Play, GitBranch, Loader2, ChevronLeft, ChevronRight, Brain, AlertTriangle, Zap } from "lucide-react";
import {
  api,
  type SimulationRun,
  type SimulationRound,
  type BranchItem,
  type InterventionItem,
  type SSEEvent,
} from "@/lib/api";

interface Props {
  projectId: string;
  /** 已有 runId 时直接加载；为空时显示启动面板 */
  runId: string | null;
  /** 推演完成后回调，传回 runId */
  onRunCreated?: (runId: string) => void;
}

/** SSE 流式推演日志条目 */
interface StreamLog {
  type: string;
  roundNo?: number;
  message: string;
  detail?: Record<string, unknown>;
}

export default function SimulationView({ projectId, runId, onRunCreated }: Props) {
  /* ===== 推演数据 ===== */
  const [run, setRun] = useState<SimulationRun | null>(null);
  const [rounds, setRounds] = useState<SimulationRound[]>([]);
  const [branches, setBranches] = useState<BranchItem[]>([]);
  const [interventions, setInterventions] = useState<InterventionItem[]>([]);

  /* ===== 轮次导航 ===== */
  const [activeRound, setActiveRound] = useState<number>(1);

  /* ===== 流式推演状态 ===== */
  const [streaming, setStreaming] = useState(false);
  const [streamLogs, setStreamLogs] = useState<StreamLog[]>([]);
  const [streamForm, setStreamForm] = useState({ run_name: "主世界线_v1", max_rounds: 3 });
  const abortRef = useRef<(() => void) | null>(null);

  /* ===== 干预表单 ===== */
  const [showIntervention, setShowIntervention] = useState(false);
  const [interventionForm, setInterventionForm] = useState({
    title: "", raw_input: "", intervention_type: "evidence_revealed", target_round_no: 2,
  });
  const [applying, setApplying] = useState(false);

  /* ===== 事件详情展开 ===== */
  const [expandedEventId, setExpandedEventId] = useState<string | null>(null);

  /** 加载已有推演数据（含重试，SSE 完成后数据库可能有短暂延迟） */
  const loadRunData = useCallback(async (rid: string, retries = 2) => {
    for (let attempt = 0; attempt <= retries; attempt++) {
      try {
        const [roundsData, branchData, ivData] = await Promise.all([
          api.listRounds(projectId, rid),
          api.listBranches(projectId, rid).catch(() => [] as BranchItem[]),
          api.listInterventions(projectId).catch(() => [] as InterventionItem[]),
        ]);
        setRun(roundsData.run);
        setRounds(roundsData.rounds);
        setBranches(branchData);
        setInterventions(ivData);
        if (roundsData.rounds.length > 0) {
          setActiveRound(roundsData.rounds[roundsData.rounds.length - 1].round_no);
        }
        return; // 成功则退出
      } catch (err) {
        console.error(`加载推演数据失败 (第${attempt + 1}次):`, err);
        if (attempt < retries) {
          await new Promise((r) => setTimeout(r, 1000 * (attempt + 1)));
        }
      }
    }
  }, [projectId]);

  useEffect(() => {
    if (runId) loadRunData(runId);
  }, [runId, loadRunData]);

  /** 启动流式推演 */
  const startStream = () => {
    setStreaming(true);
    setStreamLogs([]);
    let capturedRunId: string | null = null;

    const abort = api.streamSimulation(
      projectId,
      { run_name: streamForm.run_name, max_rounds: streamForm.max_rounds },
      (event: SSEEvent) => {
        const log: StreamLog = { type: event.type, message: "" };

        switch (event.type) {
          case "simulation_started":
            log.message = "推演启动...";
            break;
          case "round_started":
            log.roundNo = event.round_no as number;
            log.message = `第 ${event.round_no} 轮开始`;
            break;
          case "decision_results": {
            log.roundNo = event.round_no as number;
            const decisions = event.decisions as Array<Record<string, unknown>>;
            log.message = `第 ${event.round_no} 轮决策完成 · ${decisions.length} 个 Agent`;
            log.detail = { decisions };
            break;
          }
          case "round_completed": {
            log.roundNo = event.round_no as number;
            const actions = event.accepted_actions as unknown[];
            const events = event.events as unknown[];
            log.message = `第 ${event.round_no} 轮完成 · ${actions.length} 个动作 · ${events.length} 个事件`;
            break;
          }
          case "simulation_completed": {
            const summary = event.summary as Record<string, unknown>;
            log.message = `推演完成 · ${summary.total_rounds} 轮 · ${summary.total_events} 个事件`;
            break;
          }
          case "simulation_result": {
            const result = event.result as Record<string, unknown>;
            capturedRunId = result.run_id as string;
            log.message = `结果已保存`;
            break;
          }
          case "error":
            log.message = `错误: ${event.detail}`;
            break;
          default:
            log.message = event.type;
        }
        setStreamLogs((prev) => [...prev, log]);
      },
      () => {
        setStreaming(false);
        if (capturedRunId) {
          onRunCreated?.(capturedRunId);
          loadRunData(capturedRunId);
        }
      },
      (err) => {
        setStreaming(false);
        // SSE 连接中断但已获取 runId 时，仍尝试加载结果
        if (capturedRunId) {
          onRunCreated?.(capturedRunId);
          loadRunData(capturedRunId);
          setStreamLogs((prev) => [...prev, { type: "warning", message: `连接中断，正在加载已保存的结果...` }]);
        } else {
          setStreamLogs((prev) => [...prev, { type: "error", message: `连接失败: ${err.message}` }]);
        }
      },
    );
    abortRef.current = abort;
  };

  /** 创建并应用干预 */
  const handleIntervention = async () => {
    if (!runId) return;
    setApplying(true);
    try {
      const iv = await api.createIntervention(projectId, {
        run_id: runId,
        target_round_no: interventionForm.target_round_no,
        intervention_type: interventionForm.intervention_type,
        title: interventionForm.title,
        raw_input: interventionForm.raw_input,
      });
      await api.applyIntervention(projectId, iv.intervention_id, {
        new_run_name: `${interventionForm.title}_分支`,
        max_rounds: 3,
      });
      const [ivs, brs] = await Promise.all([
        api.listInterventions(projectId),
        api.listBranches(projectId, runId),
      ]);
      setInterventions(ivs);
      setBranches(brs);
      setShowIntervention(false);
    } catch (err) {
      alert("干预失败: " + String(err));
    } finally {
      setApplying(false);
    }
  };

  /** 当前轮次的事件 */
  const currentRound = rounds.find((r) => r.round_no === activeRound);
  const currentEvents = currentRound?.events ?? [];
  const currentState = currentRound?.state?.snapshot_json ?? {};

  /* ===== 未启动推演：显示启动面板 ===== */
  if (!runId && !streaming) {
    return (
      <div className="flex flex-col items-center justify-center h-64 gap-4">
        <Play className="w-12 h-12 text-[var(--accent)] opacity-40" />
        <p className="text-[var(--text-muted)]">配置并启动 LLM 推演</p>
        <div className="flex items-center gap-3">
          <input
            value={streamForm.run_name}
            onChange={(e) => setStreamForm((f) => ({ ...f, run_name: e.target.value }))}
            placeholder="推演名称"
            className="px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm w-48"
          />
          <label className="text-xs text-[var(--text-muted)]">轮数：</label>
          <input
            type="number" min={1} max={10}
            value={streamForm.max_rounds}
            onChange={(e) => setStreamForm((f) => ({ ...f, max_rounds: Number(e.target.value) }))}
            className="w-16 px-2 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm"
          />
          <button
            onClick={startStream}
            className="px-4 py-2 rounded-lg bg-[var(--accent)] text-white text-sm hover:bg-[var(--accent-hover)] transition-colors"
          >
            流式推演
          </button>
        </div>
      </div>
    );
  }

  /* ===== 流式推演进行中 ===== */
  if (streaming) {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <Loader2 className="w-5 h-5 animate-spin text-[var(--accent)]" />
          <span className="text-sm font-medium">LLM 推演进行中...</span>
          <button
            onClick={() => abortRef.current?.()}
            className="ml-auto text-xs px-3 py-1 rounded bg-red-500/20 text-red-300 hover:bg-red-500/30"
          >
            中止
          </button>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4 max-h-96 overflow-y-auto space-y-1.5">
          {streamLogs.map((log, i) => (
            <div key={i} className="flex items-start gap-2 text-xs">
              <span className={`shrink-0 mt-0.5 w-2 h-2 rounded-full ${
                log.type === "error" ? "bg-red-400" :
                log.type === "round_completed" ? "bg-green-400" :
                log.type === "decision_results" ? "bg-amber-400" : "bg-blue-400"
              }`} />
              <span className="text-[var(--text-muted)]">{log.message}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  /* ===== 主视图：轮次导航 + 事件列表 + 决策详情 ===== */
  return (
    <div className="space-y-4">
      {/* 顶部：推演概览 + 操作 */}
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <Play className="w-5 h-5 text-[var(--accent)]" />
          {run?.run_name ?? "推演"}
        </h2>
        <div className="flex items-center gap-3">
          {run ? (
            <span className="text-xs px-2 py-1 rounded bg-green-500/20 text-green-300">
              {run.status} · {run.current_round}/{run.max_rounds} 轮
            </span>
          ) : null}
          <button
            onClick={() => setShowIntervention(!showIntervention)}
            className="text-xs px-3 py-1.5 rounded-lg bg-[var(--accent)] text-white hover:bg-[var(--accent-hover)] transition-colors"
          >
            + 干预实验
          </button>
        </div>
      </div>

      {/* 干预表单 */}
      {showIntervention ? (
        <div className="rounded-xl border border-[var(--accent)]/30 bg-[var(--accent)]/5 p-4 space-y-3">
          <h3 className="text-sm font-medium">创建干预变量</h3>
          <div className="grid grid-cols-2 gap-3">
            <input
              placeholder="干预标题"
              value={interventionForm.title}
              onChange={(e) => setInterventionForm((f) => ({ ...f, title: e.target.value }))}
              className="px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm"
            />
            <select
              value={interventionForm.intervention_type}
              onChange={(e) => setInterventionForm((f) => ({ ...f, intervention_type: e.target.value }))}
              className="px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm"
            >
              <option value="evidence_revealed">证据曝光</option>
              <option value="info_exposed">信息泄露</option>
              <option value="public_statement">公开声明</option>
              <option value="manual_adjustment">手动调整</option>
            </select>
          </div>
          <textarea
            placeholder="描述干预内容..."
            value={interventionForm.raw_input}
            onChange={(e) => setInterventionForm((f) => ({ ...f, raw_input: e.target.value }))}
            className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm h-20 resize-none"
          />
          <div className="flex items-center gap-3">
            <label className="text-xs text-[var(--text-muted)]">目标轮次：</label>
            <input
              type="number" min={1} max={run?.max_rounds ?? 10}
              value={interventionForm.target_round_no}
              onChange={(e) => setInterventionForm((f) => ({ ...f, target_round_no: Number(e.target.value) }))}
              className="w-16 px-2 py-1 rounded bg-[var(--bg)] border border-[var(--border)] text-sm"
            />
            <button
              onClick={handleIntervention}
              disabled={applying || !interventionForm.title || !interventionForm.raw_input}
              className="ml-auto px-4 py-1.5 rounded-lg bg-[var(--accent)] text-white text-sm disabled:opacity-50"
            >
              {applying ? "执行中..." : "应用干预"}
            </button>
          </div>
        </div>
      ) : null}

      {/* 轮次导航栏 */}
      {rounds.length > 0 ? (
        <div className="flex items-center gap-2">
          <button
            onClick={() => setActiveRound((r) => Math.max(1, r - 1))}
            disabled={activeRound <= 1}
            className="p-1 rounded hover:bg-[var(--bg-hover)] disabled:opacity-30"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          {rounds.map((r) => (
            <button
              key={r.round_no}
              onClick={() => setActiveRound(r.round_no)}
              className={`px-3 py-1 rounded-md text-xs transition-colors ${
                activeRound === r.round_no
                  ? "bg-[var(--accent)] text-white"
                  : "bg-[var(--bg-hover)] text-[var(--text-muted)] hover:text-[var(--text)]"
              }`}
            >
              第 {r.round_no} 轮
            </button>
          ))}
          <button
            onClick={() => setActiveRound((r) => Math.min(rounds.length, r + 1))}
            disabled={activeRound >= rounds.length}
            className="p-1 rounded hover:bg-[var(--bg-hover)] disabled:opacity-30"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
          <span className="ml-2 text-xs text-[var(--text-muted)]">
            {currentEvents.length} 个事件
          </span>
        </div>
      ) : null}

      {/* 世界状态指标 */}
      {currentState.metrics ? (
        <div className="flex flex-wrap gap-2">
          {Object.entries(currentState.metrics as Record<string, unknown>)
            .filter(([k]) => !["scenario_type", "active_agents"].includes(k))
            .map(([key, val]) => (
              <span key={key} className="text-xs px-2 py-1 rounded bg-[var(--bg-hover)] text-[var(--text-muted)]">
                {key}: {typeof val === "number" ? (val as number).toFixed(2) : String(val)}
              </span>
            ))}
        </div>
      ) : null}

      {/* 事件列表（含 LLM 决策详情） */}
      <div className="space-y-2">
        {currentEvents.map((ev) => {
          const payload = ev.payload_json ?? {};
          const isExpanded = expandedEventId === ev.id;
          const decisionSource = payload.decision_source as string | undefined;
          const isLLM = decisionSource?.includes("llm");

          return (
            <div
              key={ev.id}
              className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] overflow-hidden"
            >
              {/* 事件头部 */}
              <button
                onClick={() => setExpandedEventId(isExpanded ? null : ev.id)}
                className="w-full px-4 py-3 flex items-start gap-3 text-left hover:bg-[var(--bg-hover)] transition-colors"
              >
                <div
                  className="w-2 h-2 rounded-full mt-1.5 shrink-0"
                  style={{
                    backgroundColor:
                      (ev.importance_score ?? 0) > 0.8 ? "#ef4444" :
                      (ev.importance_score ?? 0) > 0.6 ? "#f59e0b" : "#22c55e",
                  }}
                />
                <div className="flex-1 min-w-0">
                  <div className="text-sm font-medium flex items-center gap-2">
                    {ev.title}
                    {isLLM ? (
                      <span className="inline-flex items-center gap-0.5 text-[10px] px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-300">
                        <Brain className="w-3 h-3" /> LLM
                      </span>
                    ) : null}
                    {!isLLM && decisionSource ? (
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300">
                        规则
                      </span>
                    ) : null}
                  </div>
                  {ev.description ? (
                    <div className="text-xs text-[var(--text-muted)] mt-1 line-clamp-2">{ev.description}</div>
                  ) : null}
                </div>
                {ev.importance_score != null ? (
                  <span className="text-xs text-[var(--text-muted)] shrink-0">
                    {(ev.importance_score * 100).toFixed(0)}%
                  </span>
                ) : null}
              </button>

              {/* 展开：LLM 决策详情 */}
              {isExpanded ? (
                <div className="px-4 pb-3 pt-1 border-t border-[var(--border)] space-y-2">
                  <DecisionDetail payload={payload} />
                </div>
              ) : null}
            </div>
          );
        })}
      </div>

      {/* 分支列表 */}
      {branches.length > 0 ? (
        <div>
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-[var(--accent)]" />
            假设分支（{branches.length}）
          </h3>
          <div className="space-y-2">
            {branches.map((br) => (
              <div key={br.id} className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] px-4 py-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium">{br.branch_name}</span>
                  <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
                    {br.probability_score != null ? <span>概率 {(br.probability_score * 100).toFixed(0)}%</span> : null}
                    {br.risk_score != null ? <span>风险 {(br.risk_score * 100).toFixed(0)}%</span> : null}
                  </div>
                </div>
                {br.trigger_reason ? (
                  <div className="text-xs text-[var(--text-muted)] mt-1">{br.trigger_reason}</div>
                ) : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {/* 干预历史 */}
      {interventions.length > 0 ? (
        <div>
          <h3 className="text-sm font-semibold mb-3">干预历史（{interventions.length}）</h3>
          <div className="space-y-2">
            {interventions.map((iv) => (
              <div key={iv.id} className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] px-4 py-3 flex items-center justify-between">
                <div>
                  <span className="text-sm">{iv.title}</span>
                  <span className="text-xs text-[var(--text-muted)] ml-2">{iv.intervention_type}</span>
                </div>
                <span className={`text-xs px-2 py-0.5 rounded ${iv.status === "applied" ? "bg-green-500/20 text-green-300" : "bg-amber-500/20 text-amber-300"}`}>
                  {iv.status === "applied" ? "已应用" : "待处理"}
                </span>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

/** LLM 决策详情子组件 */
function DecisionDetail({ payload }: { payload: Record<string, unknown> }) {
  const summary = payload.decision_summary as string | undefined;
  const rationale = payload.decision_rationale as string | undefined;
  const selectedAction = payload.selected_action_type as string | undefined;
  const priorityScore = payload.priority_score as number | undefined;
  const riskScore = payload.risk_score as number | undefined;
  const reflectionNotes = payload.reflection_notes as string[] | undefined;
  const llmError = payload.llm_error as string | undefined;
  const source = payload.decision_source as string | undefined;

  return (
    <div className="space-y-2 text-xs">
      {/* 决策来源 */}
      <div className="flex items-center gap-2">
        <span className="text-[var(--text-muted)]">决策来源：</span>
        <span className={`px-1.5 py-0.5 rounded ${
          source?.includes("llm") ? "bg-purple-500/20 text-purple-300" : "bg-blue-500/20 text-blue-300"
        }`}>
          {source ?? "unknown"}
        </span>
        {selectedAction ? (
          <>
            <span className="text-[var(--text-muted)]">选中动作：</span>
            <span className="px-1.5 py-0.5 rounded bg-green-500/20 text-green-300">{selectedAction}</span>
          </>
        ) : null}
      </div>

      {/* 评分 */}
      {(priorityScore != null || riskScore != null) ? (
        <div className="flex items-center gap-4">
          {priorityScore != null ? (
            <span className="flex items-center gap-1">
              <Zap className="w-3 h-3 text-amber-400" />
              优先级 {(priorityScore * 100).toFixed(0)}%
            </span>
          ) : null}
          {riskScore != null ? (
            <span className="flex items-center gap-1">
              <AlertTriangle className="w-3 h-3 text-red-400" />
              风险 {(riskScore * 100).toFixed(0)}%
            </span>
          ) : null}
        </div>
      ) : null}

      {/* 决策总结 */}
      {summary ? (
        <div>
          <span className="text-[var(--text-muted)]">决策总结：</span>
          <span className="text-[var(--text)]">{summary}</span>
        </div>
      ) : null}

      {/* 决策理由 */}
      {rationale ? (
        <div>
          <span className="text-[var(--text-muted)]">决策理由：</span>
          <span className="text-[var(--text)]">{rationale}</span>
        </div>
      ) : null}

      {/* 反思笔记 */}
      {reflectionNotes && reflectionNotes.length > 0 ? (
        <div>
          <span className="text-[var(--text-muted)]">反思笔记：</span>
          <span className="text-[var(--text)]">{reflectionNotes.join("；")}</span>
        </div>
      ) : null}

      {/* LLM 错误 */}
      {llmError ? (
        <div className="px-2 py-1 rounded bg-red-500/10 text-red-300">
          LLM 降级：{llmError}
        </div>
      ) : null}
    </div>
  );
}
