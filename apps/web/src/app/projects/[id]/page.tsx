"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import {
  Shield, FileText, Network, Users, Play, GitBranch,
  ChevronRight, Loader2, CheckCircle, AlertCircle, Clock, ClipboardList,
  BarChart3, FolderOpen,
} from "lucide-react";
import { api, type ProjectDetail, type DocumentItem, type EntityItem } from "@/lib/api";
import GraphView from "@/components/GraphView";
import AgentsView from "@/components/AgentsView";
import SimulationView from "@/components/SimulationView";
import ReportView from "@/components/ReportView";
import DashboardView from "@/components/DashboardView";
import DocumentManager from "@/components/DocumentManager";
import EntityDrawer from "@/components/EntityDrawer";

/** 流程步骤定义 */
const STEPS = [
  { key: "import", label: "导入材料", icon: FileText },
  { key: "extract", label: "抽取图谱", icon: Network },
  { key: "agents", label: "初始化角色", icon: Users },
  { key: "simulate", label: "运行模拟", icon: Play },
  { key: "branch", label: "干预分支", icon: GitBranch },
  { key: "report", label: "生成报告", icon: ClipboardList },
] as const;

type StepKey = (typeof STEPS)[number]["key"];

/** 步骤状态 */
interface StepState {
  status: "idle" | "loading" | "done" | "error";
  message?: string;
}

/** 视图类型 */
type ViewType = "dashboard" | "documents" | "graph" | "timeline" | "agents" | "simulation" | "sim-graph" | "report" | null;

export default function ProjectPage() {
  const { id } = useParams<{ id: string }>();
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selectedEntity, setSelectedEntity] = useState<EntityItem | null>(null);
  const [steps, setSteps] = useState<Record<StepKey, StepState>>({
    import: { status: "idle" },
    extract: { status: "idle" },
    agents: { status: "idle" },
    simulate: { status: "idle" },
    branch: { status: "idle" },
    report: { status: "idle" },
  });
  const [activeView, setActiveView] = useState<ViewType>("dashboard");
  const [runId, setRunId] = useState<string | null>(null);

  /** 更新单个步骤状态 */
  const updateStep = useCallback((key: StepKey, state: Partial<StepState>) => {
    setSteps((prev) => ({ ...prev, [key]: { ...prev[key], ...state } }));
  }, []);

  /** 加载项目信息并恢复历史步骤状态 */
  useEffect(() => {
    if (!id) return;

    const restore = async () => {
      try {
        const proj = await api.getProject(id);
        setProject(proj);

        const docs = await api.listDocuments(id);
        setDocuments(docs);

        // 根据已有数据恢复步骤状态
        if (docs.length > 0) {
          updateStep("import", { status: "done", message: `已导入 ${docs.length} 份材料` });
        }

        if ((proj.entity_count ?? 0) > 0) {
          updateStep("extract", {
            status: "done",
            message: `实体 ${proj.entity_count ?? 0} · 关系 ${proj.relationship_count ?? 0}`,
          });
        }

        if ((proj.agent_count ?? 0) > 0) {
          updateStep("agents", {
            status: "done",
            message: `${proj.agent_count} 个角色`,
          });
        }

        // 检查是否有推演记录
        if ((proj.simulation_run_count ?? 0) > 0) {
          try {
            const dashboard = await api.getDashboard(id);
            if (dashboard.latest_run) {
              const latestRunId = String(dashboard.latest_run.id ?? "");
              if (latestRunId) {
                setRunId(latestRunId);
                updateStep("simulate", {
                  status: "done",
                  message: `${dashboard.latest_run.current_round ?? 0}/${dashboard.latest_run.max_rounds ?? 0} 轮完成`,
                });
                updateStep("branch", { status: "done", message: "查看模拟详情和分支" });
                updateStep("report", { status: "done", message: "查看或生成推演报告" });
              }
            }
          } catch { /* dashboard 加载失败不影响基本恢复 */ }
        }

        // 如果有已完成的步骤，自动切到合适的视图
        if ((proj.simulation_run_count ?? 0) > 0) {
          setActiveView("dashboard");
        } else if ((proj.agent_count ?? 0) > 0) {
          setActiveView("agents");
        } else if ((proj.entity_count ?? 0) > 0) {
          setActiveView("graph");
        } else if (docs.length > 0) {
          setActiveView("documents");
        }
      } catch (err) {
        console.error("加载项目失败:", err);
      }
    };

    restore();
  }, [id, updateStep]);

  /** 步骤1：导入 Demo 材料 */
  const handleImport = async () => {
    if (!project) return;
    updateStep("import", { status: "loading", message: "正在导入示例材料..." });
    try {
      const code = project.scenario_type === "case_reasoning" ? "case_demo_001" : "social_demo_001";
      await api.importDemo(id, code);
      const docs = await api.listDocuments(id);
      setDocuments(docs);
      updateStep("import", { status: "done", message: `已导入 ${docs.length} 份材料` });
    } catch (err) {
      updateStep("import", { status: "error", message: String(err) });
    }
  };

  /** 步骤2：抽取实体关系 */
  const handleExtract = async () => {
    updateStep("extract", { status: "loading", message: "正在抽取实体和关系..." });
    try {
      const result = await api.extract(id, "rule");
      updateStep("extract", {
        status: "done",
        message: `实体 ${result.entity_count} · 关系 ${result.relationship_count} · 事件 ${result.timeline_event_count}`,
      });
      setActiveView("graph");
    } catch (err) {
      updateStep("extract", { status: "error", message: String(err) });
    }
  };

  /** 步骤3：初始化 Agent */
  const handleInitAgents = async () => {
    updateStep("agents", { status: "loading", message: "正在初始化角色..." });
    try {
      const result = await api.initAgents(id);
      updateStep("agents", {
        status: "done",
        message: `${result.agent_count} 个角色 · ${result.roles.join(", ")}`,
      });
      setActiveView("agents");
    } catch (err) {
      updateStep("agents", { status: "error", message: String(err) });
    }
  };

  /** 步骤4：打开流式推演面板 */
  const handleSimulate = () => {
    setActiveView("simulation");
    if (!runId) {
      updateStep("simulate", { status: "loading", message: "请在右侧配置并启动推演..." });
    }
  };

  /** 推演完成回调 */
  const handleRunCreated = (newRunId: string) => {
    setRunId(newRunId);
    updateStep("simulate", { status: "done", message: "推演完成" });
  };

  /** 步骤5：查看分支 */
  const handleViewBranches = () => {
    if (!runId) return;
    setActiveView("simulation");
    updateStep("branch", { status: "done", message: "查看模拟详情和分支" });
  };

  /** 步骤6：生成报告 */
  const handleReport = () => {
    setActiveView("report");
    updateStep("report", { status: "done", message: "查看或生成推演报告" });
  };

  /** 步骤处理器映射 */
  const handlers: Record<StepKey, () => void> = {
    import: handleImport,
    extract: handleExtract,
    agents: handleInitAgents,
    simulate: handleSimulate,
    branch: handleViewBranches,
    report: handleReport,
  };

  /** 视图切换按钮 — dashboard 和 documents 始终可见 */
  const viewTabs: { key: ViewType; label: string; icon: typeof Network; always?: boolean; requires?: StepKey }[] = [
    { key: "dashboard", label: "仪表盘", icon: BarChart3, always: true },
    { key: "documents", label: "文档", icon: FolderOpen, always: true },
    { key: "graph", label: "图谱", icon: Network, requires: "extract" },
    { key: "timeline", label: "时间线", icon: Clock, requires: "extract" },
    { key: "agents", label: "角色", icon: Users, requires: "agents" },
    { key: "simulation", label: "推演", icon: Play, requires: "agents" },
    { key: "sim-graph", label: "推演图谱", icon: Network, requires: "simulate" },
    { key: "report", label: "报告", icon: ClipboardList, requires: "simulate" },
  ];

  if (!project) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-[var(--accent)]" />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      {/* 顶部导航 */}
      <header className="border-b border-[var(--border)] px-6 py-3 flex items-center gap-3">
        <a href="/" className="flex items-center gap-2 text-[var(--text-muted)] hover:text-[var(--text)]">
          <Shield className="w-5 h-5" />
        </a>
        <ChevronRight className="w-4 h-4 text-[var(--text-muted)]" />
        <a href="/projects" className="text-sm text-[var(--text-muted)] hover:text-[var(--text)]">项目</a>
        <ChevronRight className="w-4 h-4 text-[var(--text-muted)]" />
        <span className="font-medium">{project.name}</span>
        <span className="text-xs px-2 py-0.5 rounded bg-[var(--bg-hover)] text-[var(--text-muted)]">
          {project.scenario_type === "case_reasoning" ? "案件推理" : "舆情推演"}
        </span>
      </header>

      <div className="flex-1 flex">
        {/* 左侧：流程步骤 */}
        <aside className="w-72 border-r border-[var(--border)] p-4 flex flex-col gap-2">
          <h3 className="text-xs text-[var(--text-muted)] uppercase tracking-wider mb-2 px-2">
            分析流程
          </h3>
          {STEPS.map((step, idx) => {
            const state = steps[step.key];
            const Icon = step.icon;
            const isDisabled =
              state.status === "loading" ||
              (idx > 0 && steps[STEPS[idx - 1].key].status !== "done");
            return (
              <button
                key={step.key}
                onClick={handlers[step.key]}
                disabled={isDisabled}
                className={`
                  flex items-center gap-3 px-3 py-3 rounded-lg text-left text-sm
                  transition-colors duration-150
                  ${state.status === "done" ? "bg-green-500/10 border border-green-500/20" : ""}
                  ${state.status === "loading" ? "bg-[var(--accent)]/10 border border-[var(--accent)]/20" : ""}
                  ${state.status === "error" ? "bg-red-500/10 border border-red-500/20" : ""}
                  ${state.status === "idle" ? "hover:bg-[var(--bg-hover)] border border-transparent" : ""}
                  ${isDisabled && state.status === "idle" ? "opacity-40 cursor-not-allowed" : ""}
                `}
              >
                {state.status === "loading" ? (
                  <Loader2 className="w-5 h-5 animate-spin text-[var(--accent)]" />
                ) : state.status === "done" ? (
                  <CheckCircle className="w-5 h-5 text-green-400" />
                ) : state.status === "error" ? (
                  <AlertCircle className="w-5 h-5 text-red-400" />
                ) : (
                  <Icon className="w-5 h-5 text-[var(--text-muted)]" />
                )}
                <div className="flex-1 min-w-0">
                  <div className="font-medium">{step.label}</div>
                  {state.message && (
                    <div className="text-xs text-[var(--text-muted)] truncate mt-0.5">
                      {state.message}
                    </div>
                  )}
                </div>
              </button>
            );
          })}

          {/* 文档列表 */}
          {documents.length > 0 && (
            <div className="mt-4 pt-4 border-t border-[var(--border)]">
              <h4 className="text-xs text-[var(--text-muted)] uppercase tracking-wider mb-2 px-2">
                已导入材料
              </h4>
              {documents.map((doc) => (
                <div key={doc.id} className="px-3 py-2 text-xs text-[var(--text-muted)] flex items-center gap-2">
                  <FileText className="w-3.5 h-3.5" />
                  <span className="truncate">{doc.name}</span>
                </div>
              ))}
            </div>
          )}
        </aside>

        {/* 右侧：内容区 */}
        <main className="flex-1 flex flex-col">
          {/* 视图切换标签 — 始终显示 */}
          <div className="border-b border-[var(--border)] px-6 py-2 flex items-center gap-1">
              {viewTabs
                .filter((tab) => tab.always || (tab.requires && steps[tab.requires].status === "done"))
                .map((tab) => {
                  const Icon = tab.icon;
                  return (
                    <button
                      key={tab.key}
                      onClick={() => setActiveView(tab.key)}
                      className={`px-3 py-1.5 rounded-md text-xs flex items-center gap-1.5 transition-colors ${
                        activeView === tab.key
                          ? "bg-[var(--accent)]/15 text-[var(--accent)]"
                          : "text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5" />
                      {tab.label}
                    </button>
                  );
                })}
          </div>

          {/* 视图内容 */}
          <div className="flex-1 p-6">
            {!activeView && (
              <div className="h-full flex items-center justify-center text-[var(--text-muted)]">
                <div className="text-center">
                  <Network className="w-16 h-16 mx-auto mb-4 opacity-20" />
                  <p>按左侧流程依次执行，开始分析</p>
                </div>
              </div>
            )}
            {activeView === "dashboard" && <DashboardView projectId={id} />}
            {activeView === "documents" && <DocumentManager projectId={id} />}
            {activeView === "graph" && (
              <GraphView projectId={id} onSelectEntity={setSelectedEntity} />
            )}
            {activeView === "timeline" && <TimelineView projectId={id} />}
            {activeView === "agents" && <AgentsView projectId={id} />}
            {activeView === "simulation" && (
              <SimulationView projectId={id} runId={runId} onRunCreated={handleRunCreated} />
            )}
            {activeView === "sim-graph" && runId && (
              <GraphView projectId={id} runId={runId} onSelectEntity={setSelectedEntity} />
            )}
            {activeView === "report" && (
              <ReportView projectId={id} runId={runId} />
            )}
          </div>
        </main>
      </div>

      {/* 实体详情抽屉 */}
      <EntityDrawer entity={selectedEntity} onClose={() => setSelectedEntity(null)} />
    </div>
  );
}

/** 时间线视图（内联，轻量） */
function TimelineView({ projectId }: { projectId: string }) {
  const [events, setEvents] = useState<Awaited<ReturnType<typeof api.getTimeline>>>([]);

  useEffect(() => {
    api.getTimeline(projectId).then(setEvents).catch(console.error);
  }, [projectId]);

  return (
    <div>
      <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
        <Clock className="w-5 h-5 text-[var(--accent)]" />
        事件时间线（{events.length}）
      </h2>
      <div className="relative pl-6">
        {/* 竖线 */}
        <div className="absolute left-2 top-0 bottom-0 w-px bg-[var(--border)]" />
        <div className="space-y-4">
          {events.map((ev) => (
            <div key={ev.id} className="relative">
              {/* 圆点 */}
              <div
                className="absolute -left-4 top-2 w-3 h-3 rounded-full border-2 border-[var(--bg)]"
                style={{
                  backgroundColor:
                    (ev.importance_score ?? 0) > 0.8 ? "#ef4444" :
                    (ev.importance_score ?? 0) > 0.6 ? "#f59e0b" : "#22c55e",
                }}
              />
              <div className="rounded-lg border border-[var(--border)] bg-[var(--bg-card)] px-4 py-3">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-medium">{ev.title}</span>
                  <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
                    {ev.happened_at_label && <span>{ev.happened_at_label}</span>}
                    {ev.event_type && (
                      <span className="px-1.5 py-0.5 rounded bg-[var(--bg-hover)]">{ev.event_type}</span>
                    )}
                  </div>
                </div>
                {ev.description && (
                  <p className="text-xs text-[var(--text-muted)] leading-relaxed">{ev.description}</p>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
