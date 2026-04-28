import { Card, CardContent, EmptyState, IconSymbol } from "@/components/ui";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

export function EvolutionTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  return (
    <Card>
      <CardContent>
        <EmptyState
          icon="trending_up"
          title="Evolution / 流式仿真"
          description={`Phase 4c 将上线流式仿真界面（设计稿 line 220-340）：System Stream + Timeline + Agent Inspector 三栏式。当前已记录 ${ws.runs.length} 次推演。`}
          action={
            <span className="font-label-caps text-[11px] text-outline">
              <IconSymbol name="schedule" size={14} className="align-middle mr-1" />
              Phase 4c
            </span>
          }
        />
      </CardContent>
    </Card>
  );
}
