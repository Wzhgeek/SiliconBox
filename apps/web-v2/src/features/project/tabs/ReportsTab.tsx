import { Card, CardContent, EmptyState, Badge } from "@/components/ui";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

export function ReportsTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { reports } = ws;
  if (!reports.length) {
    return (
      <Card>
        <CardContent>
          <EmptyState
            icon="description"
            title="尚无报告"
            description="Phase 4c 将上线报告创建（fast/balanced/deep）+ 流式问答（chat/stream）+ md/pdf 下载。"
          />
        </CardContent>
      </Card>
    );
  }
  return (
    <div className="space-y-stack-md">
      {reports.map((r) => (
        <Card key={r.id}>
          <CardContent className="flex items-center justify-between gap-stack-md">
            <div className="flex flex-col gap-1 min-w-0">
              <div className="font-h2 text-body-md text-on-surface truncate">{r.title}</div>
              <div className="flex items-center gap-2 text-[11px] font-data-mono text-outline">
                <Badge variant="outline">{r.report_type}</Badge>
                {r.mode && <Badge variant="primary">{r.mode}</Badge>}
                <span>{new Date(r.created_at).toLocaleString("zh-CN")}</span>
              </div>
            </div>
            <Badge variant={r.status === "completed" || r.status === "success" ? "success" : "outline"}>
              {r.status}
            </Badge>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
