import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Spinner,
  EmptyState,
  IconSymbol,
  Badge,
  Button,
} from "@/components/ui";
import { TopAppBar, Breadcrumb } from "@/components/layout";
import { projects, ApiError } from "@/api";

/**
 * Phase 3 占位版：仅展示项目元信息 + dashboard 聚合。
 * Phase 4 会替换为完整的 7-Tab 工作台 + useProjectWorkspace hook + 3 套 SSE。
 */
export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();

  const projectQuery = useQuery({
    queryKey: ["projects", id, "detail"],
    queryFn: () => projects.getProject(id!),
    enabled: !!id,
  });

  const dashboardQuery = useQuery({
    queryKey: ["projects", id, "dashboard"],
    queryFn: () => projects.getDashboard(id!),
    enabled: !!id,
  });

  if (!id) {
    return (
      <>
        <TopAppBar title="Project" />
        <div className="p-margin">
          <EmptyState icon="error" title="无效的项目 ID" />
        </div>
      </>
    );
  }

  if (projectQuery.isLoading) {
    return (
      <>
        <TopAppBar title="Project" />
        <div className="p-margin">
          <Spinner label="加载项目详情…" />
        </div>
      </>
    );
  }

  if (projectQuery.error) {
    return (
      <>
        <TopAppBar title="Project" />
        <div className="p-margin">
          <EmptyState
            icon="error"
            title="加载失败"
            description={
              projectQuery.error instanceof ApiError
                ? projectQuery.error.message
                : String(projectQuery.error)
            }
            action={
              <Button asChild variant="ghost">
                <Link to="/projects">
                  <IconSymbol name="arrow_back" size={16} />
                  返回项目列表
                </Link>
              </Button>
            }
          />
        </div>
      </>
    );
  }

  const project = projectQuery.data!;
  const dashboard = dashboardQuery.data;

  return (
    <>
      <TopAppBar
        title={project.name}
        steps={[
          { label: "Step 1 · Import", active: false },
          { label: "Step 2 · Extract", active: false },
          { label: "Step 3 · Agents", active: false },
          { label: "Step 4 · Simulate", active: true },
          { label: "Step 5 · Reports", active: false },
        ]}
        actions={
          <>
            <Badge variant="outline">{project.scenario_type}</Badge>
            <Badge variant={project.status === "active" ? "success" : "outline"}>
              {project.status}
            </Badge>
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
          items={[
            { label: "Projects", to: "/projects" },
            { label: project.name },
          ]}
        />

        {/* 临时占位提示：Phase 4 将替换为完整工作台 */}
        <Card>
          <CardHeader>
            <CardTitle>
              <IconSymbol name="construction" size={20} className="text-tertiary" />
              工作台占位 · Phase 4 将上线
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="font-body-sm text-body-sm text-on-surface-variant leading-relaxed">
              当前为 Phase 3 路由骨架。Phase 4 会引入 <code className="font-data-mono text-tertiary">useProjectWorkspace</code> 状态机 hook、7 个 Tab（Overview / Graph / Timeline / Agents / Evolution / Reports / History）以及 3 套 SSE 流（extract / simulation / reportChat）。
            </p>
            <pre className="mt-stack-sm font-data-mono text-data-mono text-[12px] bg-surface-container-lowest border border-outline-variant/30 rounded p-3 overflow-x-auto">
{JSON.stringify(
  {
    project: {
      id: project.id,
      code: project.code,
      scenario_type: project.scenario_type,
      document_count: project.document_count,
      job_count: project.job_count,
      entity_count: project.entity_count,
      relationship_count: project.relationship_count,
      agent_count: project.agent_count,
      simulation_run_count: project.simulation_run_count,
    },
    dashboard_keys: dashboard ? Object.keys(dashboard) : null,
  },
  null,
  2,
)}
            </pre>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
