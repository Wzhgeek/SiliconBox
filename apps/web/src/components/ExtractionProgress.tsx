import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

interface ExtractionProgressProps {
  nodesCount: number;
  edgesCount: number;
  batchIndex: number;
  totalBatches: number;
  running: boolean;
}

export default function ExtractionProgress({
  nodesCount,
  edgesCount,
  batchIndex,
  totalBatches,
  running,
}: ExtractionProgressProps) {
  const progressPct = totalBatches > 0 ? Math.round((batchIndex / totalBatches) * 100) : 0;

  return (
    <Card className={cn("mb-4", running && "border-emerald-500/30")}>
      <CardContent className="p-4 space-y-3">
        {/* Status text */}
        <div className="flex items-center gap-2 text-sm">
          {running ? (
            <span className="relative flex size-2.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400/75 opacity-75" />
              <span className="relative inline-flex size-2.5 rounded-full bg-emerald-500" />
            </span>
          ) : (
            <span className="size-2.5 rounded-full bg-muted-foreground/40" />
          )}
          <span className="text-muted-foreground">
            已发现{" "}
            <span className="font-medium text-foreground">{nodesCount}</span>{" "}
            个实体，{" "}
            <span className="font-medium text-foreground">{edgesCount}</span>{" "}
            条关系，第{" "}
            <span className="font-medium text-foreground">
              {batchIndex}/{totalBatches}
            </span>{" "}
            批次
          </span>
        </div>

        {/* Progress bar */}
        <Progress value={progressPct} className="h-1.5" />

        {/* Percentage label */}
        <div className="flex justify-end">
          <span className="text-xs text-muted-foreground">{progressPct}%</span>
        </div>
      </CardContent>
    </Card>
  );
}
