import { type ReactNode } from "react";
import { IconSymbol } from "@/components/ui";
import { cn } from "@/lib/utils";

/**
 * 顶部 AppBar。设计稿基线：!-- Simulation Engine --.txt line 184-218。
 *
 * 用法（在每个 Page 内组合）：
 *   <TopAppBar title="Project Alpha-Sim" steps={steps} actions={<>...</>} />
 */

export interface AppBarStep {
  label: string;
  active?: boolean;
  to?: string;
  onClick?: () => void;
}

export interface TopAppBarProps {
  title: ReactNode;
  /** 顶栏中部步骤导航（项目工作台用） */
  steps?: AppBarStep[];
  /** 右侧自定义按钮区 */
  actions?: ReactNode;
  className?: string;
}

export function TopAppBar({ title, steps, actions, className }: TopAppBarProps) {
  return (
    <header
      className={cn(
        "flex justify-between items-center w-full h-16 px-6",
        "fixed top-0 right-0 z-30 ml-64 max-w-[calc(100%-16rem)]",
        "bg-surface-container-low/60 backdrop-blur-md border-b border-white/10",
        className,
      )}
    >
      {/* 左：标题 + 步骤 */}
      <div className="flex items-center gap-6 min-w-0">
        <h1 className="font-h2 text-body-md font-black text-on-surface tracking-widest uppercase truncate">
          {title}
        </h1>
        {steps && steps.length > 0 && (
          <nav className="hidden lg:flex items-center gap-6 ml-4">
            {steps.map((s) => (
              <button
                key={s.label}
                onClick={s.onClick}
                className={cn(
                  "pb-1 font-display text-[11px] font-medium uppercase tracking-widest transition-all",
                  "active:opacity-80",
                  s.active
                    ? "text-primary border-b-2 border-primary hover:text-primary-fixed-dim"
                    : "text-outline hover:text-primary-fixed-dim",
                )}
              >
                {s.label}
              </button>
            ))}
          </nav>
        )}
      </div>

      {/* 右：actions */}
      <div className="flex items-center gap-4 shrink-0">
        {actions}
      </div>
    </header>
  );
}

/** 默认占位的 AppBar（仅用于 Phase 3-5 还未接入完整业务的页面） */
export function PlaceholderAppBar({ title }: { title: ReactNode }) {
  return (
    <TopAppBar
      title={title}
      actions={
        <div className="flex items-center gap-2 border-l border-white/10 pl-4">
          <button
            type="button"
            className="text-outline hover:text-primary-fixed-dim transition-all p-1"
            aria-label="Notifications"
          >
            <IconSymbol name="notifications" size={20} />
          </button>
          <button
            type="button"
            className="text-outline hover:text-primary-fixed-dim transition-all p-1"
            aria-label="Terminal"
          >
            <IconSymbol name="terminal" size={20} />
          </button>
        </div>
      }
    />
  );
}
