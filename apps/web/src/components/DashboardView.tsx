"use client";

import { useEffect, useState } from "react";
import {
  BarChart3, FileText, Network, Users, Play, GitBranch,
  Loader2, AlertCircle, Zap, BookOpen,
} from "lucide-react";
import { api, type ProjectDashboard } from "@/lib/api";

interface Props {
  projectId: string;
}

/** 统计卡片 */
function StatCard({ icon: Icon, label, value, color }: {
  icon: typeof BarChart3; label: string; value: number | string; color: string;
}) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] p-4 flex items-center gap-3">
      <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${color}`}>
        <Icon className="w-5 h-5" />
      </div>
      <div>
        <div className="text-2xl font-bold">{value}</div>
        <div className="text-xs text-[var(--text-muted)]">{label}</div>
      </div>
    </div>
  );
}

/** 摘要卡片 */
function SummaryCard({ title, icon: Icon, children }: {
  title: string; icon: typeof BarChart3; children: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] p-4">
      <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
        <Icon className="w-4 h-4 text-[var(--accent)]" />
        {title}
      </h3>
      {children}
    </div>
  );
}

export default function DashboardView({ projectId }: Props) {
  const [dashboard, setDashboard] = useState<ProjectDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api.getDashboard(projectId)
      .then(setDashboard)
      .catch((err) => setError(String(err)))
      .finally(() => setLoading(false));
  }, [projectId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-[var(--accent)]" />
      </div>
    );
  }

  if (error || !dashboard) {
    return (
      <div className="flex items-center justify-center h-64 text-red-400 gap-2">
        <AlertCircle className="w-5 h-5" />
        <span>{error || "加载失败"}</span>
      </div>
    );
  }

  const { counts, graph_stats, latest_run, latest_round_summary, latest_report_summary, scenario_template } = dashboard;

  return (
    <div className="space-y-6">
      <h2 className="text-lg font-semibold flex items-center gap-2">
        <BarChart3 className="w-5 h-5 text-[var(--accent)]" />
        项目仪表盘
      </h2>

      {/* 统计卡片 */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <StatCard icon={FileText} label="文档" value={counts.document_count ?? 0} color="bg-blue-500/15 text-blue-400" />
        <StatCard icon={Network} label="实体" value={counts.entity_count ?? 0} color="bg-green-500/15 text-green-400" />
        <StatCard icon={GitBranch} label="关系" value={counts.relationship_count ?? 0} color="bg-purple-500/15 text-purple-400" />
        <StatCard icon={Users} label="Agent" value={counts.agent_count ?? 0} color="bg-orange-500/15 text-orange-400" />
        <StatCard icon={Play} label="推演" value={counts.simulation_run_count ?? 0} color="bg-cyan-500/15 text-cyan-400" />
        <StatCard icon={GitBranch} label="分支" value={counts.branch_count ?? 0} color="bg-pink-500/15 text-pink-400" />
      </div>

      {/* 图谱统计 */}
      {graph_stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <StatCard icon={Network} label="图谱节点" value={graph_stats.node_count ?? 0} color="bg-emerald-500/15 text-emerald-400" />
          <StatCard icon={GitBranch} label="图谱边" value={graph_stats.edge_count ?? 0} color="bg-teal-500/15 text-teal-400" />
        </div>
      )}

      {/* 摘要区域 */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* 最新推演 */}
        <SummaryCard title="最新推演" icon={Play}>
          {latest_run ? (
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-[var(--text-muted)]">名称</span>
                <span>{String(latest_run.run_name ?? "-")}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--text-muted)]">状态</span>
                <span className={`px-2 py-0.5 rounded text-xs ${
                  latest_run.status === "completed" ? "bg-green-500/15 text-green-400" : "bg-yellow-500/15 text-yellow-400"
                }`}>{String(latest_run.status ?? "-")}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--text-muted)]">轮次</span>
                <span>{String(latest_run.current_round ?? 0)} / {String(latest_run.max_rounds ?? "-")}</span>
              </div>
            </div>
          ) : (
            <p className="text-sm text-[var(--text-muted)]">暂无推演记录</p>
          )}
        </SummaryCard>

        {/* 最新轮次摘要 */}
        <SummaryCard title="最新轮次摘要" icon={Zap}>
          {latest_round_summary ? (
            <pre className="text-xs text-[var(--text-muted)] whitespace-pre-wrap overflow-auto max-h-40">
              {JSON.stringify(latest_round_summary, null, 2)}
            </pre>
          ) : (
            <p className="text-sm text-[var(--text-muted)]">暂无轮次数据</p>
          )}
        </SummaryCard>

        {/* 最新报告 */}
        <SummaryCard title="最新报告" icon={BookOpen}>
          {latest_report_summary ? (
            <pre className="text-xs text-[var(--text-muted)] whitespace-pre-wrap overflow-auto max-h-40">
              {JSON.stringify(latest_report_summary, null, 2)}
            </pre>
          ) : (
            <p className="text-sm text-[var(--text-muted)]">暂无报告</p>
          )}
        </SummaryCard>

        {/* 场景模板 */}
        <SummaryCard title="场景模板" icon={BarChart3}>
          {scenario_template ? (
            <pre className="text-xs text-[var(--text-muted)] whitespace-pre-wrap overflow-auto max-h-40">
              {JSON.stringify(scenario_template, null, 2)}
            </pre>
          ) : (
            <p className="text-sm text-[var(--text-muted)]">暂无场景模板</p>
          )}
        </SummaryCard>
      </div>
    </div>
  );
}
