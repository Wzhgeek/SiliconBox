import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Spinner,
  IconSymbol,
  Badge,
} from "@/components/ui";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";
import { DocumentsPanel } from "../DocumentsPanel";

/**
 * Overview Tab — 项目元信息 + 8 项指标 + 文档管理 + dashboard 聚合 JSON。
 */
export function OverviewTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { project, dashboard, isLoadingDashboard, documents, isLoadingDocuments, projectId } = ws;
  if (!project) return <Spinner label="加载项目数据…" />;

  const stats: Array<{ label: string; value: number; icon: string; color: string }> = [
    { label: "Documents", value: project.document_count ?? 0, icon: "description", color: "text-primary" },
    { label: "Entities", value: project.entity_count ?? 0, icon: "data_object", color: "text-secondary-fixed" },
    { label: "Relationships", value: project.relationship_count ?? 0, icon: "share", color: "text-tertiary" },
    { label: "Agents", value: project.agent_count ?? 0, icon: "smart_toy", color: "text-primary-fixed-dim" },
    { label: "Simulations", value: project.simulation_run_count ?? 0, icon: "play_circle", color: "text-secondary" },
    { label: "Branches", value: project.branch_count ?? 0, icon: "alt_route", color: "text-tertiary-fixed" },
    { label: "Interventions", value: project.intervention_count ?? 0, icon: "add_alert", color: "text-tertiary" },
    { label: "Jobs", value: project.job_count ?? 0, icon: "task_alt", color: "text-outline" },
  ];

  return (
    <div className="space-y-margin">
      <Card>
        <CardHeader>
          <CardTitle>
            <IconSymbol name="info" size={20} className="text-primary" />
            项目元信息
          </CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-stack-md font-body-sm text-body-sm">
            <div>
              <dt className="font-label-caps text-label-caps text-outline">名称</dt>
              <dd className="text-on-surface">{project.name}</dd>
            </div>
            <div>
              <dt className="font-label-caps text-label-caps text-outline">代号</dt>
              <dd className="font-data-mono text-tertiary">{project.code}</dd>
            </div>
            <div>
              <dt className="font-label-caps text-label-caps text-outline">场景</dt>
              <dd>
                <Badge variant="outline">{project.scenario_type}</Badge>
              </dd>
            </div>
            <div>
              <dt className="font-label-caps text-label-caps text-outline">状态</dt>
              <dd>
                <Badge variant={project.status === "active" ? "success" : "outline"}>
                  {project.status}
                </Badge>
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="font-label-caps text-label-caps text-outline">描述</dt>
              <dd className="text-on-surface-variant whitespace-pre-wrap">
                {project.description || "（无描述）"}
              </dd>
            </div>
            <div>
              <dt className="font-label-caps text-label-caps text-outline">创建</dt>
              <dd className="font-data-mono text-[12px] text-on-surface-variant">
                {new Date(project.created_at).toLocaleString("zh-CN")}
              </dd>
            </div>
            <div>
              <dt className="font-label-caps text-label-caps text-outline">更新</dt>
              <dd className="font-data-mono text-[12px] text-on-surface-variant">
                {new Date(project.updated_at).toLocaleString("zh-CN")}
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      <DocumentsPanel
        projectId={projectId}
        scenarioType={project.scenario_type}
        documents={documents}
        isLoading={isLoadingDocuments}
      />

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-gutter">
        {stats.map((s) => (
          <Card key={s.label}>
            <CardContent className="p-stack-md flex flex-col items-start gap-1">
              <IconSymbol name={s.icon} size={20} className={s.color} />
              <div className="font-data-mono text-h2 tabular-nums text-on-surface">{s.value}</div>
              <div className="font-label-caps text-[10px] uppercase tracking-widest text-outline">
                {s.label}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {isLoadingDashboard ? (
        <Spinner label="加载 dashboard…" />
      ) : dashboard ? (
        <Card>
          <CardHeader>
            <CardTitle>
              <IconSymbol name="dashboard" size={20} className="text-secondary-fixed" />
              Dashboard 聚合（原始 JSON）
            </CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="font-data-mono text-data-mono text-[11px] bg-surface-container-lowest border border-outline-variant/30 rounded p-3 overflow-x-auto max-h-96">
{JSON.stringify(dashboard, null, 2)}
            </pre>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
