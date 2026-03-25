"use client";

import { useEffect, useState } from "react";
import { Users, ChevronRight, Brain, Activity, X, Loader2 } from "lucide-react";
import { api, type AgentItem, type AgentDetail, type AgentSessionRound } from "@/lib/api";

/** 角色类型中文映射 */
const ROLE_LABEL: Record<string, string> = {
  investigator: "调查者", witness: "证人", suspect: "嫌疑人",
  official: "官方", opinion_leader: "意见领袖", spreader: "传播者",
};
const ROLE_COLOR: Record<string, string> = {
  investigator: "bg-blue-500/20 text-blue-300",
  witness: "bg-amber-500/20 text-amber-300",
  suspect: "bg-red-500/20 text-red-300",
  official: "bg-emerald-500/20 text-emerald-300",
  opinion_leader: "bg-purple-500/20 text-purple-300",
  spreader: "bg-cyan-500/20 text-cyan-300",
};

interface Props { projectId: string; }

export default function AgentsView({ projectId }: Props) {
  const [agents, setAgents] = useState<AgentItem[]>([]);
  const [detail, setDetail] = useState<AgentDetail | null>(null);
  const [sessions, setSessions] = useState<AgentSessionRound[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<"trajectory" | "memory" | "sessions">("trajectory");

  useEffect(() => {
    api.listAgents(projectId).then(setAgents).catch(console.error);
  }, [projectId]);

  /** 点击 Agent 卡片加载详情 */
  const handleSelect = async (agentId: string) => {
    setLoading(true);
    setDetail(null);
    setSessions([]);
    setActiveTab("trajectory");
    try {
      const [d, s] = await Promise.all([
        api.getAgentDetail(projectId, agentId),
        api.getAgentSessions(projectId, agentId).catch(() => ({ rounds: [] as AgentSessionRound[] })),
      ]);
      setDetail(d);
      setSessions(s.rounds);
    } catch (err) {
      console.error("加载 Agent 详情失败:", err);
    } finally {
      setLoading(false);
    }
  };

  /* ===== Agent 详情面板 ===== */
  if (detail) {
    const agent = detail.agent;
    const entityName = detail.entity_name || (agent.persona_json as Record<string, string>).entity_name || "未知";
    return (
      <div className="space-y-4">
        {/* 顶部 */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button onClick={() => setDetail(null)} className="text-xs px-2 py-1 rounded bg-[var(--bg-hover)] text-[var(--text-muted)] hover:text-[var(--text)]">
              ← 返回列表
            </button>
            <span className={`text-xs px-2 py-0.5 rounded-full ${ROLE_COLOR[agent.role_type] || "bg-gray-500/20 text-gray-300"}`}>
              {ROLE_LABEL[agent.role_type] || agent.role_type}
            </span>
            <span className="font-semibold">{entityName}</span>
          </div>
        </div>

        {/* Tab 切换 */}
        <div className="flex items-center gap-1 border-b border-[var(--border)] pb-1">
          {([
            { key: "trajectory" as const, label: "决策轨迹", icon: Activity },
            { key: "memory" as const, label: "记忆/信念", icon: Brain },
            { key: "sessions" as const, label: "会话记录", icon: ChevronRight },
          ]).map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={`px-3 py-1.5 rounded-md text-xs flex items-center gap-1.5 transition-colors ${
                  activeTab === tab.key ? "bg-[var(--accent)]/15 text-[var(--accent)]" : "text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />{tab.label}
              </button>
            );
          })}
        </div>

        {/* 轨迹视图 */}
        {activeTab === "trajectory" && (
          <div className="space-y-2">
            {detail.trajectory.length === 0 ? (
              <p className="text-sm text-[var(--text-muted)] text-center py-4">暂无轨迹数据（需先运行推演）</p>
            ) : detail.trajectory.map((pt) => (
              <div key={pt.round_no} className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] px-4 py-3">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs px-2 py-0.5 rounded bg-blue-500/20 text-blue-300">第 {pt.round_no} 轮</span>
                  {pt.selected_action && (
                    <span className="text-xs px-2 py-0.5 rounded bg-green-500/20 text-green-300">{pt.selected_action}</span>
                  )}
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs text-[var(--text-muted)]">
                  {pt.pressure_level != null && <span>压力: {(pt.pressure_level * 100).toFixed(0)}%</span>}
                  {pt.knowledge_score != null && <span>知识: {(pt.knowledge_score * 100).toFixed(0)}%</span>}
                </div>
                {pt.last_actions.length > 0 && (
                  <div className="text-xs text-[var(--text-muted)] mt-1">动作: {pt.last_actions.join(", ")}</div>
                )}
                {pt.belief_hints.length > 0 && (
                  <div className="text-xs text-[var(--text-muted)] mt-1">信念: {pt.belief_hints.join("；")}</div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* 记忆视图 */}
        {activeTab === "memory" && (
          <div className="space-y-3">
            <JsonBlock title="记忆视图" data={detail.memory_view} />
            <JsonBlock title="信念视图" data={detail.beliefs_view} />
            <JsonBlock title="最新状态" data={detail.latest_state} />
          </div>
        )}

        {/* 会话记录 */}
        {activeTab === "sessions" && (
          <div className="space-y-2">
            {sessions.length === 0 ? (
              <p className="text-sm text-[var(--text-muted)] text-center py-4">暂无会话记录</p>
            ) : sessions.map((s) => (
              <div key={s.round_no} className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] px-4 py-3 space-y-2">
                <div className="text-xs px-2 py-0.5 rounded bg-blue-500/20 text-blue-300 inline-block">第 {s.round_no} 轮</div>
                {Object.keys(s.observation_summary).length > 0 && <JsonBlock title="观察" data={s.observation_summary} />}
                {s.candidate_actions.length > 0 && (
                  <div className="text-xs">
                    <span className="text-[var(--text-muted)]">候选动作: </span>
                    {s.candidate_actions.map((a, i) => (
                      <span key={i} className="mr-2 px-1.5 py-0.5 rounded bg-[var(--bg-hover)]">{String(a.action_type || a.type || JSON.stringify(a).slice(0, 30))}</span>
                    ))}
                  </div>
                )}
                {Object.keys(s.final_decision).length > 0 && <JsonBlock title="最终决策" data={s.final_decision} />}
                {s.reflection_notes.length > 0 && (
                  <div className="text-xs text-[var(--text-muted)]">反思: {s.reflection_notes.join("；")}</div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  /* ===== Agent 列表 ===== */
  return (
    <div>
      <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
        <Users className="w-5 h-5 text-[var(--accent)]" />
        角色列表（{agents.length}）
      </h2>
      {loading && (
        <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-[var(--accent)]" /></div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {agents.map((agent) => (
          <button
            key={agent.id}
            onClick={() => handleSelect(agent.id)}
            className="text-left rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4 hover:border-[var(--accent)]/50 transition-colors"
          >
            <div className="flex items-center gap-2 mb-3">
              <span className={`text-xs px-2 py-0.5 rounded-full ${ROLE_COLOR[agent.role_type] || "bg-gray-500/20 text-gray-300"}`}>
                {ROLE_LABEL[agent.role_type] || agent.role_type}
              </span>
              <span className="text-sm font-medium">
                {(agent.persona_json as Record<string, string>).entity_name || "未知"}
              </span>
              <ChevronRight className="w-3.5 h-3.5 text-[var(--text-muted)] ml-auto" />
            </div>
            <div className="space-y-1.5 text-xs text-[var(--text-muted)]">
              <div>目标：{agent.goals_json.join("、") || "无"}</div>
              <div>特质：{agent.traits_json.join("、") || "无"}</div>
              <div>信念：{agent.beliefs_json.join("、") || "无"}</div>
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}

/** JSON 数据展示块 */
function JsonBlock({ title, data }: { title: string; data: Record<string, unknown> }) {
  if (!data || Object.keys(data).length === 0) return null;
  return (
    <div className="text-xs">
      <span className="text-[var(--text-muted)] font-medium">{title}：</span>
      <pre className="mt-1 p-2 rounded bg-[var(--bg)] text-[var(--text-muted)] overflow-x-auto max-h-32 overflow-y-auto whitespace-pre-wrap">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}
