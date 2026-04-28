import { IconSymbol } from "@/components/ui";
import { cn } from "@/lib/utils";
import { STEP_DEFINITIONS, type StepKey, type StepState } from "./types";

/**
 * 步骤指示器（横向）。
 * 每步显示：图标 / 名称 / 状态 / 简短消息，当前 step 高亮。
 */
export interface StepPanelProps {
  steps: Record<StepKey, StepState>;
  current: StepKey;
  className?: string;
}

const statusToColor: Record<StepState["status"], string> = {
  idle: "text-outline border-outline-variant/30",
  loading: "text-primary border-primary/40",
  done: "text-secondary-fixed border-secondary-fixed/40",
  error: "text-error border-error/40",
};

export function StepPanel({ steps, current, className }: StepPanelProps) {
  return (
    <ol className={cn("grid grid-cols-2 sm:grid-cols-4 gap-stack-sm", className)}>
      {STEP_DEFINITIONS.map((def, idx) => {
        const state = steps[def.key];
        const isCurrent = def.key === current;
        return (
          <li
            key={def.key}
            className={cn(
              "relative flex items-center gap-3 px-3 py-2.5 rounded-lg border bg-surface-container/60",
              statusToColor[state.status],
              isCurrent && "ring-2 ring-primary/30 shadow-[0_0_18px_rgba(173,198,255,0.18)]",
            )}
          >
            <div className="flex flex-col items-center gap-1 shrink-0">
              <IconSymbol
                name={def.icon}
                size={20}
                filled={state.status === "done"}
                className={cn(state.status === "done" && "text-secondary-fixed")}
              />
              <span className="font-data-mono text-[10px] uppercase tracking-widest text-outline">
                {String(idx + 1).padStart(2, "0")}
              </span>
            </div>
            <div className="min-w-0 flex-1">
              <div className="font-display text-body-sm uppercase tracking-tight text-on-surface">
                {def.label}
              </div>
              <div className="font-body-sm text-[11px] text-on-surface-variant truncate">
                {state.message ?? state.status}
              </div>
            </div>
            {state.status === "loading" && (
              <span
                aria-hidden
                className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-primary animate-pulse"
              />
            )}
          </li>
        );
      })}
    </ol>
  );
}
