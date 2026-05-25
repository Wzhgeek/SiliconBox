import { Clock } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { TimelineEvent } from "@/lib/api";

interface TimelineTabProps {
  timeline: TimelineEvent[];
}

export function TimelineTab({ timeline }: TimelineTabProps) {
  const sorted = [...timeline].sort((a, b) => {
    const tA = a.happened_at_label ?? "";
    const tB = b.happened_at_label ?? "";
    // 降序：最新的在最上面，最底部的 timeLabel 是最早的
    return tB.localeCompare(tA) || (b.round_no ?? 0) - (a.round_no ?? 0);
  });
  return (
    <>
      <h2 className="text-lg font-semibold flex items-center gap-2 mb-4">
        <Clock className="w-5 h-5 text-emerald-500" />
        时间线 ({timeline.length})
      </h2>
      <div className="relative pl-6">
        <div className="absolute left-2 top-0 bottom-0 w-px bg-border" />
        <div className="space-y-3">
          {sorted.map((ev) => (
            <div key={ev.id} className="relative">
              <div className="absolute -left-4 top-2.5 w-2.5 h-2.5 rounded-full border-2 border-background" style={{
                backgroundColor: (ev.importance_score ?? 0) > 0.8 ? "#ef4444" : (ev.importance_score ?? 0) > 0.6 ? "#f59e0b" : "#22c55e"
              }} />
              <Card><CardContent className="p-3">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-medium">{ev.title}</span>
                  <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
                    {ev.happened_at_label && <span>{ev.happened_at_label}</span>}
                    <Badge variant="outline" className="text-[9px]">{ev.event_type}</Badge>
                  </div>
                </div>
                {ev.description && <p className="text-xs text-muted-foreground">{ev.description}</p>}
              </CardContent></Card>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
