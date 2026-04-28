import { Card, CardContent, EmptyState, Badge, IconSymbol } from "@/components/ui";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

export function HistoryTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { runs } = ws;
  if (!runs.length) {
    return (
      <Card>
        <CardContent>
          <EmptyState
            icon="history"
            title="尚无历史推演"
            description="Phase 4c 将提供推演重命名 / 删除 / 回放（按 round 切换图谱与时间线）。"
          />
        </CardContent>
      </Card>
    );
  }
  return (
    <div className="space-y-stack-md">
      {runs.map((r) => (
        <Card key={r.id}>
          <CardContent className="flex items-center justify-between gap-stack-md">
            <div className="flex flex-col gap-1 min-w-0">
              <div className="flex items-center gap-2">
                <IconSymbol name="play_circle" size={16} className="text-primary" />
                <div className="font-h2 text-body-md text-on-surface truncate">{r.run_name}</div>
              </div>
              <div className="flex items-center gap-2 text-[11px] font-data-mono text-outline">
                <Badge variant="outline">
                  Round {r.current_round} / {r.max_rounds}
                </Badge>
                {r.parent_run_id && <Badge variant="tertiary">分支</Badge>}
                {r.stop_reason && <Badge variant="warning">{r.stop_reason}</Badge>}
                <span>{new Date(r.created_at).toLocaleString("zh-CN")}</span>
              </div>
            </div>
            <Badge
              variant={
                r.status === "completed" || r.status === "success"
                  ? "success"
                  : r.status === "failed"
                    ? "error"
                    : "outline"
              }
            >
              {r.status}
            </Badge>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
