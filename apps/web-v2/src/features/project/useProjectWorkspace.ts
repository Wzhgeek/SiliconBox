/**
 * 项目工作台核心状态机 hook。
 *
 * 业务不变量（参见 notes 第 4 / 9 章）：
 *   - 业务动作集中在 hook 中，展示组件只接收数据和回调
 *   - 抽取 → 图谱/时间线；Agent 初始化 → Agent 列表；仿真 → Round/Branch/Report
 *   - 推断 step 状态时优先用计数（document_count / entity_count / agent_count / run_count）
 *
 * Phase 4a：实现数据加载 + Tab 切换 + step 状态推断。
 * Phase 4b：增加 mutation（importDemo / upload / delete / promote / agent CRUD ...）。
 * Phase 4c：增加 SSE（extractStream / streamSimulation / chatReportStream）。
 */

import { useMemo, useState, useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  projects,
  agents as agentsApi,
  simulations as simsApi,
  reports as reportsApi,
  type ProjectDetail,
  type ProjectDashboard,
  type DocumentItem,
  type EntityItem,
  type GraphResponse,
  type TimelineEventItem,
  type AgentItem,
  type SimulationRunItem,
  type ReportItem,
  type ID,
} from "@/api";
import { useToast } from "@/components/ui";
import type { StepKey, StepState, TabKey } from "./types";

export interface UseProjectWorkspaceReturn {
  /* ===== 标识 ===== */
  projectId: ID;

  /* ===== 数据 ===== */
  project: ProjectDetail | undefined;
  dashboard: ProjectDashboard | undefined;
  documents: DocumentItem[];
  entities: EntityItem[];
  graph: GraphResponse | undefined;
  timeline: TimelineEventItem[];
  agents: AgentItem[];
  runs: SimulationRunItem[];
  reports: ReportItem[];

  /* ===== loading 状态 ===== */
  isLoadingProject: boolean;
  isLoadingDashboard: boolean;
  isLoadingDocuments: boolean;
  isLoadingGraph: boolean;
  isLoadingTimeline: boolean;
  isLoadingAgents: boolean;
  isLoadingRuns: boolean;
  isLoadingReports: boolean;

  /* ===== Step 状态机 ===== */
  steps: Record<StepKey, StepState>;
  /** 当前应该突出的 step（基于完成度推断） */
  currentStep: StepKey;

  /* ===== Tab 切换 ===== */
  activeTab: TabKey;
  setActiveTab: (tab: TabKey) => void;

  /* ===== 操作 ===== */
  refresh: () => void;
  refreshProject: () => void;
  refreshDocuments: () => void;
  refreshGraph: () => void;
  refreshTimeline: () => void;
  refreshAgents: () => void;
  refreshRuns: () => void;
  refreshReports: () => void;

  /* ===== Toast ===== */
  toast: ReturnType<typeof useToast>["toast"];
}

export function useProjectWorkspace(projectId: ID): UseProjectWorkspaceReturn {
  const qc = useQueryClient();
  const { toast } = useToast();
  const [activeTab, setActiveTab] = useState<TabKey>("overview");

  /* ============ Queries ============ */

  const projectQuery = useQuery({
    queryKey: ["projects", projectId, "detail"],
    queryFn: () => projects.getProject(projectId),
    enabled: !!projectId,
  });

  const dashboardQuery = useQuery({
    queryKey: ["projects", projectId, "dashboard"],
    queryFn: () => projects.getDashboard(projectId),
    enabled: !!projectId,
  });

  const documentsQuery = useQuery({
    queryKey: ["projects", projectId, "documents"],
    queryFn: () => projects.listDocuments(projectId),
    enabled: !!projectId,
  });

  const entitiesQuery = useQuery({
    queryKey: ["projects", projectId, "entities"],
    queryFn: () => projects.listEntities(projectId),
    enabled: !!projectId,
  });

  const graphQuery = useQuery({
    queryKey: ["projects", projectId, "graph"],
    queryFn: () => projects.getGraph(projectId),
    enabled: !!projectId && (activeTab === "graph" || activeTab === "evolution"),
  });

  const timelineQuery = useQuery({
    queryKey: ["projects", projectId, "timeline"],
    queryFn: () => projects.getTimeline(projectId),
    enabled: !!projectId && (activeTab === "timeline" || activeTab === "overview"),
  });

  const agentsQuery = useQuery({
    queryKey: ["projects", projectId, "agents"],
    queryFn: () => agentsApi.listAgents(projectId),
    enabled: !!projectId,
  });

  const runsQuery = useQuery({
    queryKey: ["projects", projectId, "simulations"],
    queryFn: () => simsApi.listSimulations(projectId, 50),
    enabled: !!projectId,
  });

  const reportsQuery = useQuery({
    queryKey: ["projects", projectId, "reports"],
    queryFn: () => reportsApi.listReports(projectId),
    enabled: !!projectId && (activeTab === "reports" || activeTab === "overview"),
  });

  /* ============ Step 状态推断 ============ */

  const steps = useMemo<Record<StepKey, StepState>>(() => {
    const docCount = documentsQuery.data?.length ?? projectQuery.data?.document_count ?? 0;
    const entityCount = entitiesQuery.data?.length ?? projectQuery.data?.entity_count ?? 0;
    const agentCount = agentsQuery.data?.length ?? projectQuery.data?.agent_count ?? 0;
    const runCount = runsQuery.data?.length ?? projectQuery.data?.simulation_run_count ?? 0;

    return {
      import: {
        status: docCount > 0 ? "done" : "idle",
        message: docCount > 0 ? `${docCount} 个文档` : "尚未导入材料",
      },
      extract: {
        status: entityCount > 0 ? "done" : docCount > 0 ? "idle" : "idle",
        engine: "llm",
        message: entityCount > 0 ? `${entityCount} 个实体` : "等待抽取",
      },
      agents: {
        status: agentCount > 0 ? "done" : "idle",
        engine: "llm",
        message: agentCount > 0 ? `${agentCount} 个 Agent` : "等待初始化",
      },
      simulate: {
        status: runCount > 0 ? "done" : "idle",
        engine: "llm",
        message: runCount > 0 ? `${runCount} 次推演` : "等待运行",
      },
    };
  }, [
    documentsQuery.data,
    entitiesQuery.data,
    agentsQuery.data,
    runsQuery.data,
    projectQuery.data,
  ]);

  const currentStep = useMemo<StepKey>(() => {
    if (steps.import.status !== "done") return "import";
    if (steps.extract.status !== "done") return "extract";
    if (steps.agents.status !== "done") return "agents";
    return "simulate";
  }, [steps]);

  /* ============ 刷新 helpers ============ */

  const refreshProject = useCallback(() => {
    qc.invalidateQueries({ queryKey: ["projects", projectId, "detail"] });
    qc.invalidateQueries({ queryKey: ["projects", projectId, "dashboard"] });
  }, [qc, projectId]);

  const refreshDocuments = useCallback(
    () => qc.invalidateQueries({ queryKey: ["projects", projectId, "documents"] }),
    [qc, projectId],
  );

  const refreshGraph = useCallback(() => {
    qc.invalidateQueries({ queryKey: ["projects", projectId, "graph"] });
    qc.invalidateQueries({ queryKey: ["projects", projectId, "entities"] });
  }, [qc, projectId]);

  const refreshTimeline = useCallback(
    () => qc.invalidateQueries({ queryKey: ["projects", projectId, "timeline"] }),
    [qc, projectId],
  );

  const refreshAgents = useCallback(
    () => qc.invalidateQueries({ queryKey: ["projects", projectId, "agents"] }),
    [qc, projectId],
  );

  const refreshRuns = useCallback(
    () => qc.invalidateQueries({ queryKey: ["projects", projectId, "simulations"] }),
    [qc, projectId],
  );

  const refreshReports = useCallback(
    () => qc.invalidateQueries({ queryKey: ["projects", projectId, "reports"] }),
    [qc, projectId],
  );

  const refresh = useCallback(() => {
    refreshProject();
    refreshDocuments();
    refreshGraph();
    refreshTimeline();
    refreshAgents();
    refreshRuns();
    refreshReports();
  }, [
    refreshProject,
    refreshDocuments,
    refreshGraph,
    refreshTimeline,
    refreshAgents,
    refreshRuns,
    refreshReports,
  ]);

  return {
    projectId,
    project: projectQuery.data,
    dashboard: dashboardQuery.data,
    documents: documentsQuery.data ?? [],
    entities: entitiesQuery.data ?? [],
    graph: graphQuery.data,
    timeline: timelineQuery.data ?? [],
    agents: agentsQuery.data ?? [],
    runs: runsQuery.data ?? [],
    reports: reportsQuery.data ?? [],
    isLoadingProject: projectQuery.isLoading,
    isLoadingDashboard: dashboardQuery.isLoading,
    isLoadingDocuments: documentsQuery.isLoading,
    isLoadingGraph: graphQuery.isLoading,
    isLoadingTimeline: timelineQuery.isLoading,
    isLoadingAgents: agentsQuery.isLoading,
    isLoadingRuns: runsQuery.isLoading,
    isLoadingReports: reportsQuery.isLoading,
    steps,
    currentStep,
    activeTab,
    setActiveTab,
    refresh,
    refreshProject,
    refreshDocuments,
    refreshGraph,
    refreshTimeline,
    refreshAgents,
    refreshRuns,
    refreshReports,
    toast,
  };
}
