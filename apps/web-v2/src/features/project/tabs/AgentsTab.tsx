import { Card, CardContent, EmptyState, Badge } from "@/components/ui";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

export function AgentsTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { agents } = ws;
  if (!agents.length) {
    return (
      <Card>
        <CardContent>
          <EmptyState
            icon="smart_toy"
            title="尚未生成 Agent"
            description="Phase 4b 将提供「一键初始化 Agent」按钮（基于已抽取的 entities/relationships/timeline）。"
          />
        </CardContent>
      </Card>
    );
  }
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter">
      {agents.map((a) => (
        <Card key={a.id}>
          <CardContent className="p-stack-md space-y-1">
            <div className="flex items-center justify-between gap-2">
              <Badge variant="primary">{a.role_type}</Badge>
              <Badge variant={a.status === "active" ? "success" : "outline"}>{a.status}</Badge>
            </div>
            <div className="font-data-mono text-[11px] text-outline truncate">{a.id}</div>
            {a.entity_id && (
              <div className="font-body-sm text-[12px] text-on-surface-variant">
                绑定实体：<span className="font-data-mono">{a.entity_id}</span>
              </div>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
