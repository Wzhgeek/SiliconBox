"use client";

import { useEffect, useState } from "react";
import { Play, GitBranch, Loader2 } from "lucide-react";
import { api, type SimulationRun, type TimelineEvent, type WorldState, type BranchItem, type InterventionItem } from "@/lib/api";

interface Props {
  projectId: string;
  runId: string;
}

export default function SimulationView({ projectId, runId }: Props) {
  const [detail, setDetail] = useState<{ run: SimulationRun; states: WorldState[]; events: TimelineEvent[] } | null>(null);
  const [interventions, setInterventions] = useState<InterventionItem[]>([]);
  const [branches, setBranches] = useState<BranchItem[]>([]);
  const [showIntervention, setShowIntervention] = useState(false);
  const [interventionForm, setInterventionForm] = useState({
    title: "", raw_input: "", intervention_type: "evidence_revealed", target_round_no: 2,
  });
  const [applying, setApplying] = useState(false);

  useEffect(() => {
    api.getSimulation(projectId, runId).then(setDetail).catch(console.error);
    api.listInterventions(projectId).then(setInterventions).catch(() => {});
    api.listBranches(projectId, runId).then(setBranches).catch(() => {});
  }, [projectId, runId]);

  /** 创建并应用干预 */
  const handleIntervention = async () => {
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

  if (!detail) {
    return <div className="flex items-center justify-center h-64"><Loader2 className="w-6 h-6 animate-spin text-[var(--accent)]" /></div>;
  }

  /** 按轮次分组事件 */
  const eventsByRound = new Map<number, TimelineEvent[]>();
  for (const ev of detail.events) {
    const round = ev.round_no ?? 0;
    if (!eventsByRound.has(round)) eventsByRound.set(round, []);
    eventsByRound.get(round)!.push(ev);
  }

  return (
    <div className="space-y-6">
      {/* 模拟概览 */}
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <Play className="w-5 h-5 text-[var(--accent)]" />
          {detail.run.run_name}
        </h2>
        <div className="flex items-center gap-3">
          <span className="text-xs px-2 py-1 rounded bg-green-500/20 text-green-300">
            {detail.run.status} · {detail.run.current_round}/{detail.run.max_rounds} 轮
          </span>
          <button
            onClick={() => setShowIntervention(!showIntervention)}
            className="text-xs px-3 py-1.5 rounded-lg bg-[var(--accent)] text-white hover:bg-[var(--accent-hover)] transition-colors"
          >
            + 干预实验
          </button>
        </div>
      </div>

      {/* 干预表单 */}
      {showIntervention && (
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
              type="number" min={1} max={detail.run.max_rounds}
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
      )}

      {/* 时间线 */}
      <div className="space-y-4">
        {Array.from(eventsByRound.entries())
          .sort(([a], [b]) => a - b)
          .map(([round, events]) => (
            <div key={round}>
              <div className="text-xs text-[var(--text-muted)] uppercase tracking-wider mb-2">
                第 {round} 轮
              </div>
              <div className="space-y-2">
                {events.map((ev) => (
                  <div
                    key={ev.id}
                    className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] px-4 py-3 flex items-start gap-3"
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
                      <div className="text-sm font-medium">{ev.title}</div>
                      {ev.description && (
                        <div className="text-xs text-[var(--text-muted)] mt-1">{ev.description}</div>
                      )}
                    </div>
                    {ev.importance_score != null && (
                      <span className="text-xs text-[var(--text-muted)] shrink-0">
                        {(ev.importance_score * 100).toFixed(0)}%
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}
      </div>

      {/* 分支列表 */}
      {branches.length > 0 && (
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
                    {br.probability_score != null && <span>概率 {(br.probability_score * 100).toFixed(0)}%</span>}
                    {br.risk_score != null && <span>风险 {(br.risk_score * 100).toFixed(0)}%</span>}
                  </div>
                </div>
                {br.trigger_reason && (
                  <div className="text-xs text-[var(--text-muted)] mt-1">{br.trigger_reason}</div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 干预历史 */}
      {interventions.length > 0 && (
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
      )}
    </div>
  );
}
