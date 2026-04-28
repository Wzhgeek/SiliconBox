import { Link } from "react-router-dom";
import {
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
  Spinner,
  EmptyState,
  IconSymbol,
  Badge,
  Button,
} from "@/components/ui";
import { TopAppBar, Breadcrumb } from "@/components/layout";
import { useProjectWorkspace } from "./useProjectWorkspace";
import { StepPanel } from "./StepPanel";
import { TAB_DEFINITIONS, type TabKey } from "./types";
import {
  OverviewTab,
  GraphTab,
  TimelineTab,
  AgentsTab,
  EvolutionTab,
  ReportsTab,
  HistoryTab,
} from "./tabs";

/**
 * 项目工作台主入口（替代 Phase 3 占位）。
 *
 * Phase 4a：完成 状态机 hook + 步骤指示器 + 7 Tab 切换 + Overview 充实化 + 其他 Tab 简版。
 * Phase 4b：实现 Documents 子面板（嵌 Overview）+ Timeline 增强 + Agents CRUD + History CRUD。
 * Phase 4c：Graph (Cytoscape) + Evolution (Simulation SSE) + Reports (ReportChat SSE)。
 */
export function ProjectWorkspace({ projectId }: { projectId: string }) {
  const ws = useProjectWorkspace(projectId);
  const { project, steps, currentStep, activeTab, setActiveTab, isLoadingProject } = ws;

  if (isLoadingProject) {
    return (
      <>
        <TopAppBar title="Project" />
        <div className="p-margin">
          <Spinner label="加载项目数据…" />
        </div>
      </>
    );
  }
  if (!project) {
    return (
      <>
        <TopAppBar title="Project" />
        <div className="p-margin">
          <EmptyState
            icon="error"
            title="项目不存在或已被删除"
            action={
              <Button asChild>
                <Link to="/projects">
                  <IconSymbol name="arrow_back" size={16} />
                  返回列表
                </Link>
              </Button>
            }
          />
        </div>
      </>
    );
  }

  return (
    <>
      <TopAppBar
        title={project.name}
        actions={
          <>
            <Badge variant="outline">{project.scenario_type}</Badge>
            <Badge variant={project.status === "active" ? "success" : "outline"}>
              {project.status}
            </Badge>
            <Button variant="ghost" size="sm" onClick={() => ws.refresh()}>
              <IconSymbol name="refresh" size={16} />
              刷新
            </Button>
            <Button variant="ghost" size="sm" asChild>
              <Link to="/projects">
                <IconSymbol name="arrow_back" size={16} />
                返回
              </Link>
            </Button>
          </>
        }
      />
      <div className="p-margin space-y-margin">
        <Breadcrumb
          items={[{ label: "Projects", to: "/projects" }, { label: project.name }]}
        />

        <StepPanel steps={steps} current={currentStep} />

        <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as TabKey)}>
          <TabsList className="overflow-x-auto">
            {TAB_DEFINITIONS.map((t) => (
              <TabsTrigger key={t.key} value={t.key}>
                <IconSymbol name={t.icon} size={16} className="mr-1.5" />
                {t.label}
              </TabsTrigger>
            ))}
          </TabsList>
          <TabsContent value="overview">
            <OverviewTab ws={ws} />
          </TabsContent>
          <TabsContent value="graph">
            <GraphTab ws={ws} />
          </TabsContent>
          <TabsContent value="timeline">
            <TimelineTab ws={ws} />
          </TabsContent>
          <TabsContent value="agents">
            <AgentsTab ws={ws} />
          </TabsContent>
          <TabsContent value="evolution">
            <EvolutionTab ws={ws} />
          </TabsContent>
          <TabsContent value="reports">
            <ReportsTab ws={ws} />
          </TabsContent>
          <TabsContent value="history">
            <HistoryTab ws={ws} />
          </TabsContent>
        </Tabs>
      </div>
    </>
  );
}
