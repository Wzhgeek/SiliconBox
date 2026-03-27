"use client";

import { useEffect, useState } from "react";
import { Users, ChevronRight, Brain, Activity, X, Loader2, Plus, Trash2, Edit3 } from "lucide-react";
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
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [creating, setCreating] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);

  const loadAgents = () => api.listAgents(projectId).then(setAgents).catch(console.error);

  useEffect(() => { loadAgents(); }, [projectId]);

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

  /** 创建 Agent */
  const handleCreate = async (data: { role_type: string; goals_json: string[]; traits_json: string[] }) => {
    setCreating(true);
    try {
      await api.createAgent(projectId, data);
      await loadAgents();
      setShowCreateDialog(false);
    } catch (err) {
      console.error("创建 Agent 失败:", err);
    } finally {
      setCreating(false);
    }
  };

  /** 删除 Agent */
  const handleDelete = async (agentId: string) => {
    if (!confirm("确定删除该角色？")) return;
    setDeleting(agentId);
    try {
      await api.deleteAgent(projectId, agentId);
      await loadAgents();
      if (detail?.agent.id === agentId) setDetail(null);
    } catch (err) {
      console.error("删除 Agent 失败:", err);
    } finally {
      setDeleting(null);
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
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <Users className="w-5 h-5 text-[var(--accent)]" />
          角色列表（{agents.length}）
        </h2>
        <button
          onClick={() => setShowCreateDialog(true)}
          className="px-3 py-1.5 rounded-md text-xs flex items-center gap-1.5 bg-[var(--accent)]/15 text-[var(--accent)] hover:bg-[var(--accent)]/25 transition-colors"
        >
          <Plus className="w-3.5 h-3.5" /> 新建角色
        </button>
      </div>
      {loading && (
        <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-[var(--accent)]" /></div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {agents.map((agent) => (
          <div
            key={agent.id}
            className="relative rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4 hover:border-[var(--accent)]/50 transition-colors"
          >
            <button onClick={() => handleSelect(agent.id)} className="text-left w-full">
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
            <button
              onClick={(e) => { e.stopPropagation(); handleDelete(agent.id); }}
              disabled={deleting === agent.id}
              className="absolute top-3 right-3 p-1 rounded text-[var(--text-muted)] hover:text-red-400 hover:bg-red-500/10 transition-colors"
              title="删除角色"
            >
              {deleting === agent.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Trash2 className="w-3.5 h-3.5" />}
            </button>
          </div>
        ))}
      </div>

      {/* 创建 Agent 弹窗 */}
      {showCreateDialog && (
        <CreateAgentDialog
          onClose={() => setShowCreateDialog(false)}
          onCreate={handleCreate}
          creating={creating}
        />
      )}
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

/** 创建 Agent 弹窗 */
function CreateAgentDialog({ onClose, onCreate, creating }: {
  onClose: () => void;
  onCreate: (data: { role_type: string; goals_json: string[]; traits_json: string[] }) => void;
  creating: boolean;
}) {
  const [roleType, setRoleType] = useState("investigator");
  const [goals, setGoals] = useState("");
  const [traits, setTraits] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onCreate({
      role_type: roleType,
      goals_json: goals.split("\n").map((s) => s.trim()).filter(Boolean),
      traits_json: traits.split("\n").map((s) => s.trim()).filter(Boolean),
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50" onClick={onClose}>
      <div className="bg-[var(--bg-card)] border border-[var(--border)] rounded-xl p-6 w-96 max-w-[90vw]" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold">新建角色</h3>
          <button onClick={onClose} className="text-[var(--text-muted)] hover:text-[var(--text)]"><X className="w-4 h-4" /></button>
        </div>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-xs text-[var(--text-muted)] block mb-1">角色类型</label>
            <select
              value={roleType}
              onChange={(e) => setRoleType(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm"
            >
              {Object.entries(ROLE_LABEL).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-[var(--text-muted)] block mb-1">目标（每行一个）</label>
            <textarea
              value={goals}
              onChange={(e) => setGoals(e.target.value)}
              rows={3}
              className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm resize-none"
              placeholder="查明真相&#10;收集证据"
            />
          </div>
          <div>
            <label className="text-xs text-[var(--text-muted)] block mb-1">特质（每行一个）</label>
            <textarea
              value={traits}
              onChange={(e) => setTraits(e.target.value)}
              rows={3}
              className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm resize-none"
              placeholder="谨慎&#10;善于观察"
            />
          </div>
          <button
            type="submit"
            disabled={creating}
            className="w-full py-2 rounded-lg bg-[var(--accent)] text-white text-sm font-medium hover:opacity-90 disabled:opacity-50 flex items-center justify-center gap-2"
          >
            {creating && <Loader2 className="w-4 h-4 animate-spin" />}
            创建
          </button>
        </form>
      </div>
    </div>
  );
}
