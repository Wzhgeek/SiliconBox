import { Loader2, CheckCircle, AlertCircle, ChevronRight } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { STEPS, type StepState, type StepKey } from "./constants";

interface StepPanelProps {
  steps: Record<StepKey, StepState>;
}

/**
 * 横向紧凑流程进度条：
 * - 4 个步骤水平排列，相邻用 ChevronRight 衔接
 * - 状态色：done=emerald / loading=emerald(spin) / error=destructive / idle=muted
 * - 引擎徽章（LLM / 规则 / 本地）保留
 * - message 通过 Tooltip 展开（hover），不再占据竖向空间
 */
export function StepPanel({ steps }: StepPanelProps) {
  return (
    <TooltipProvider delayDuration={150}>
      <div
        className="flex items-center gap-1 px-6 h-10 border-b border-border bg-muted/20 overflow-x-auto shrink-0"
        role="navigation"
        aria-label="分析流程"
      >
        <span className="text-[10px] uppercase tracking-wider text-muted-foreground mr-3 shrink-0">
          分析流程
        </span>
        {STEPS.map((step, idx) => {
          const st = steps[step.key];
          const Icon = step.icon;
          const stepBlocked = idx > 0 && steps[STEPS[idx - 1].key].status !== "done";

          const itemClass = cn(
            "flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs shrink-0 transition-colors",
            st.status === "done" && "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
            st.status === "loading" && "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
            st.status === "error" && "bg-destructive/10 text-destructive",
            st.status === "idle" && "text-muted-foreground",
            stepBlocked && st.status === "idle" && "opacity-40",
          );

          const item = (
            <div className={itemClass} role="status" aria-label={step.label}>
              {st.status === "loading" ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
              ) : st.status === "done" ? (
                <CheckCircle className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
              ) : st.status === "error" ? (
                <AlertCircle className="w-3.5 h-3.5 text-destructive shrink-0" />
              ) : (
                <Icon className="w-3.5 h-3.5 shrink-0" />
              )}
              <span className="font-medium">{step.label}</span>
              {st.engine === "llm" && (
                <Badge
                  variant="secondary"
                  className="text-[9px] px-1 py-0 h-4 font-normal bg-violet-500/15 text-violet-700 dark:text-violet-300 border-0"
                >
                  LLM
                </Badge>
              )}
              {st.engine === "rule" && (
                <Badge
                  variant="secondary"
                  className="text-[9px] px-1 py-0 h-4 font-normal bg-amber-500/15 text-amber-800 dark:text-amber-200 border-0"
                >
                  规则
                </Badge>
              )}
              {st.engine === "local" && (
                <Badge
                  variant="outline"
                  className="text-[9px] px-1 py-0 h-4 font-normal border-border text-muted-foreground"
                >
                  本地
                </Badge>
              )}
            </div>
          );

          return (
            <div key={step.key} className="flex items-center gap-1 shrink-0">
              {st.message ? (
                <Tooltip>
                  <TooltipTrigger asChild>{item}</TooltipTrigger>
                  <TooltipContent side="bottom" className="max-w-[280px]">
                    <p className={cn("text-xs", st.status === "error" && "text-destructive")}>
                      {st.message}
                    </p>
                  </TooltipContent>
                </Tooltip>
              ) : (
                item
              )}
              {idx < STEPS.length - 1 && (
                <ChevronRight className="w-3 h-3 text-muted-foreground/40 shrink-0" />
              )}
            </div>
          );
        })}
      </div>
    </TooltipProvider>
  );
}
