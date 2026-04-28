import { useMemo, useState } from "react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  IconSymbol,
  Badge,
  Button,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
  Spinner,
} from "@/components/ui";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";
import type { TimelineEventItem } from "@/api";

/**
 * Timeline Tab — 项目级时间线（GET /projects/{pid}/timeline）。
 * 业务功能：按 round_no 分组 / 按 event_type 过滤 / 详情展开。
 */
export function TimelineTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { timeline, isLoadingTimeline, refreshTimeline } = ws;
  const [filterType, setFilterType] = useState<string>("__all__");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const eventTypes = useMemo(() => {
    const set = new Set<string>();
    timeline.forEach((e) => set.add(e.event_type));
    return Array.from(set).sort();
  }, [timeline]);

  const filtered = useMemo(() => {
    if (filterType === "__all__") return timeline;
    return timeline.filter((e) => e.event_type === filterType);
  }, [timeline, filterType]);

  const grouped = useMemo(() => {
    const map = new Map<string, TimelineEventItem[]>();
    for (const ev of filtered) {
      const key = ev.round_no != null ? `Round ${ev.round_no}` : "项目级";
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(ev);
    }
    return Array.from(map.entries()).sort((a, b) => {
      // 项目级永远在最前；其余按 round_no 升序
      if (a[0] === "项目级") return -1;
      if (b[0] === "项目级") return 1;
      const an = parseInt(a[0].split(" ")[1] ?? "0", 10);
      const bn = parseInt(b[0].split(" ")[1] ?? "0", 10);
      return an - bn;
    });
  }, [filtered]);

  if (isLoadingTimeline) {
    return (
      <Card>
        <CardContent>
          <Spinner label="加载时间线…" />
        </CardContent>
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
            description="先到 Overview 的「材料管理」上传材料，再执行 LLM 抽取（Phase 4c 提供入口）。"
          />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <IconSymbol name="timeline" size={20} className="text-primary" />
          时间线 · {filtered.length} / {timeline.length}
        </CardTitle>
        <div className="flex items-center gap-stack-sm">
          <div className="w-44">
            <Select value={filterType} onValueChange={setFilterType}>
              <SelectTrigger>
                <SelectValue placeholder="筛选类型" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="__all__">全部类型</SelectItem>
                {eventTypes.map((t) => (
                  <SelectItem key={t} value={t}>
                    {t}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Button variant="ghost" size="sm" onClick={() => refreshTimeline()}>
            <IconSymbol name="refresh" size={14} />
            刷新
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-margin">
        {grouped.map(([groupKey, events]) => (
          <section key={groupKey} className="space-y-stack-sm">
            <header className="flex items-center gap-2">
              <Badge variant={groupKey === "项目级" ? "tertiary" : "primary"}>{groupKey}</Badge>
              <span className="font-label-caps text-[11px] text-outline">
                {events.length} 个事件
              </span>
            </header>
            <ul className="border-l-2 border-primary/30 pl-stack-md space-y-stack-md">
              {events.map((ev) => {
                const isExpanded = expandedId === ev.id;
                return (
                  <li key={ev.id} className="relative">
                    <span
                      className="absolute -left-[19px] top-1.5 h-2.5 w-2.5 rounded-full bg-primary border-2 border-surface-container-lowest"
                      aria-hidden
                    />
                    <button
                      type="button"
                      onClick={() => setExpandedId(isExpanded ? null : ev.id)}
                      className="w-full text-left flex flex-col gap-0.5 hover:bg-surface-container-high/40 rounded p-2 -ml-2 transition-colors"
                    >
                      <div className="flex items-center gap-2 text-[11px] font-data-mono text-outline">
                        {ev.occurred_at && (
                          <span>{new Date(ev.occurred_at).toLocaleString("zh-CN")}</span>
                        )}
                        <Badge variant="outline">{ev.event_type}</Badge>
                      </div>
                      <div className="font-body-sm text-body-sm text-on-surface">
                        {ev.title || "(无标题)"}
                      </div>
                      {ev.description && (
                        <div className="font-body-sm text-[12px] text-on-surface-variant line-clamp-2">
                          {ev.description}
                        </div>
                      )}
                      {isExpanded && (ev.attributes_json || ev.meta_json) && (
                        <pre className="mt-1 font-data-mono text-[11px] bg-surface-container-lowest border border-outline-variant/30 rounded p-2 overflow-x-auto whitespace-pre">
{JSON.stringify({ attributes_json: ev.attributes_json, meta_json: ev.meta_json }, null, 2)}
                        </pre>
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </CardContent>
    </Card>
  );
}
