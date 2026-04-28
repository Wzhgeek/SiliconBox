import { Card, CardContent, EmptyState, IconSymbol, Badge } from "@/components/ui";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

export function TimelineTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { timeline, isLoadingTimeline } = ws;
  if (isLoadingTimeline) {
    return (
      <Card>
        <CardContent>加载时间线…</CardContent>
      </Card>
    );
  }
  if (!timeline.length) {
    return (
      <Card>
        <CardContent>
          <EmptyState
            icon="timeline"
            title="时间线为空"
            description="先到 Documents 标签页上传材料并执行 LLM 抽取。"
          />
        </CardContent>
      </Card>
    );
  }
  return (
    <Card>
      <CardContent className="p-margin space-y-stack-md">
        {timeline.map((ev) => (
          <div
            key={ev.id}
            className="border-l-2 border-primary/40 pl-stack-md py-1 flex flex-col gap-0.5"
          >
            <div className="flex items-center gap-2 text-[11px] font-data-mono text-outline">
              {ev.occurred_at && <span>{new Date(ev.occurred_at).toLocaleString("zh-CN")}</span>}
              <Badge variant="outline">{ev.event_type}</Badge>
              {ev.round_no != null && (
                <Badge variant="primary">Round {ev.round_no}</Badge>
              )}
            </div>
            <div className="font-body-sm text-body-sm text-on-surface">
              {ev.title || "(无标题)"}
            </div>
            {ev.description && (
              <div className="font-body-sm text-[12px] text-on-surface-variant">
                {ev.description}
              </div>
            )}
          </div>
        ))}
        <div className="text-[11px] font-data-mono text-outline pt-2 border-t border-outline-variant/30">
          <IconSymbol name="schedule" size={14} className="align-middle mr-1" />
          完整版：Phase 4b 上线（含分组 / 筛选 / 跨 round 跳转）
        </div>
      </CardContent>
    </Card>
  );
}
