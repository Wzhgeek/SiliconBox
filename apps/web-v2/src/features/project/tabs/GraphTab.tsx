import { Card, CardContent, EmptyState, IconSymbol } from "@/components/ui";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

export function GraphTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { graph } = ws;
  return (
    <Card>
      <CardContent>
        <EmptyState
          icon="hub"
          title="Graph (Cytoscape)"
          description={`Phase 4c 将集成 cytoscape + cose-bilkent 布局；当前节点 ${graph?.nodes.length ?? 0} 条 / 边 ${graph?.edges.length ?? 0} 条。`}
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
