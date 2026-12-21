import { Suspense, lazy } from "react";
import { Loader2, Users } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { GraphViewFallback } from "./utils";
import type { GraphData } from "@/lib/api";
import type { StepKey, StepState } from "./constants";

const GraphView = lazy(() => import("@/components/GraphView"));

interface GraphTabProps {
  graph: GraphData | null;
  steps: Record<StepKey, StepState>;
  agentInitCountInput: string;
  onSetAgentInitCountInput: (v: string) => void;
  onInitAgents: () => void;
  onTapNode: (node: { id: string; type: string; label: string }) => void;
}

export function GraphTab({
  graph, steps, agentInitCountInput,
  onSetAgentInitCountInput, onInitAgents, onTapNode,
}: GraphTabProps) {
  return (
    <>
      <Card className="mb-4 border-border/80">
        <CardContent className="p-4 flex flex-col lg:flex-row lg:items-end gap-4">
          <div className="flex-1 space-y-1 min-w-0">
            <div className="text-sm font-semibold">角色初始化（LLM）</div>
            <p className="text-[11px] text-muted-foreground leading-snug">
              在图谱构建完成后，可在此一键生成角色；完成后自动进入「角色管理」以编辑提示词与行动空间。
            </p>
          </div>
          <div className="flex flex-col sm:flex-row gap-2 sm:items-end shrink-0">
            <div className="space-y-1 w-full sm:w-32">
              <Label className="text-[10px] text-muted-foreground">角色个数上限</Label>
              <Input className="h-8 text-xs" inputMode="numeric" value={agentInitCountInput} onChange={(e) => onSetAgentInitCountInput(e.target.value)} />
            </div>
            <Button
              type="button" size="sm" className="h-9 text-xs whitespace-nowrap" variant="secondary"
              disabled={steps.extract.status !== "done" || steps.agents.status === "loading"}
              onClick={() => onInitAgents()}
            >
              {steps.agents.status === "loading" ? (
                <><Loader2 className="w-3.5 h-3.5 mr-2 animate-spin" /> 初始化中…</>
              ) : (
                <><Users className="w-3.5 h-3.5 mr-2" /> 初始化角色</>
              )}
            </Button>
          </div>
        </CardContent>
      </Card>
      <div className="h-[clamp(420px,calc(100dvh-280px),860px)]">
        <Suspense fallback={<GraphViewFallback />}>
          <GraphView
            graph={graph}
            onTapNode={onTapNode}
            hideEdgeLabels={(graph?.edges?.length ?? 0) > 80}
          />
        </Suspense>
      </div>
      <div className="text-xs text-muted-foreground mt-3 px-1">
        提示：点击图谱中的「人物」节点即可提升为 Agent（用于后续运行模拟与逐轮总结）。
      </div>
    </>
  );
}
