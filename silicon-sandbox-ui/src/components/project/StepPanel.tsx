import { Loader2, CheckCircle, AlertCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import { STEPS, type StepState, type StepKey } from "./constants";

interface StepPanelProps {
  steps: Record<StepKey, StepState>;
}

export function StepPanel({ steps }: StepPanelProps) {
  return (
    <div className="w-64 border-r border-border p-4 shrink-0 flex flex-col gap-1">
      <h3 className="text-[11px] uppercase tracking-wider text-muted-foreground mb-2 px-2">分析流程</h3>
      {STEPS.map((step, idx) => {
        const st = steps[step.key];
        const Icon = step.icon;
        const stepBlocked = idx > 0 && steps[STEPS[idx - 1].key].status !== "done";
        const rowClass = cn(
          "flex items-center gap-2 px-2.5 py-2.5 rounded-md text-sm text-left relative w-full",
          st.status === "done" && "bg-emerald-500/10",
          st.status === "loading" && "bg-emerald-500/5",
          st.status === "error" && "bg-destructive/10",
          stepBlocked && st.status === "idle" && "opacity-40",
        );
        return (
          <div key={step.key} className={rowClass} role="status" aria-label={step.label}>
            {st.status === "loading" ? (
              <Loader2 className="w-4 h-4 animate-spin text-emerald-500 shrink-0" />
            ) : st.status === "done" ? (
              <CheckCircle className="w-4 h-4 text-emerald-500 shrink-0" />
            ) : st.status === "error" ? (
              <AlertCircle className="w-4 h-4 text-destructive shrink-0" />
            ) : (
              <Icon className="w-4 h-4 text-muted-foreground shrink-0" />
            )}
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5 flex-wrap">
                <span className="font-medium text-xs">{step.label}</span>
                {st.engine === "llm" && (
                  <Badge variant="secondary" className="text-[9px] px-1 py-0 h-4 font-normal shrink-0 bg-violet-500/15 text-violet-700 dark:text-violet-300 border-0">
                    LLM
                  </Badge>
                )}
                {st.engine === "rule" && (
                  <Badge variant="secondary" className="text-[9px] px-1 py-0 h-4 font-normal shrink-0 bg-amber-500/15 text-amber-800 dark:text-amber-200 border-0">
                    规则
                  </Badge>
                )}
                {st.engine === "local" && (
                  <Badge variant="secondary" className="text-[9px] px-1 py-0 h-4 font-normal shrink-0 border-border text-muted-foreground">
                    本地
                  </Badge>
                )}
              </div>
              {st.message && (
                <div className={cn(
                  "text-[10px] leading-snug",
                  st.status === "error" ? "text-destructive whitespace-normal" : "text-muted-foreground truncate",
                )}>
                  {st.message}
                </div>
              )}
            </div>
          </div>
        );
      })}
      <Separator className="my-2" />
      <p className="text-[10px] text-muted-foreground px-2 leading-snug">
        左侧仅展示各步进度，不可点击。材料与抽取在「概览」；角色编辑与「开始模拟」在「角色管理」，开始后自动进入「演化」查看图谱与 Agent 过程。
      </p>
      {steps.simulate.status === "done" && (
        <p className="px-2 text-[10px] text-muted-foreground leading-snug">
          仿真完成后，可在「演化」页右上角点击「生成报告」。
        </p>
      )}
    </div>
  );
}
