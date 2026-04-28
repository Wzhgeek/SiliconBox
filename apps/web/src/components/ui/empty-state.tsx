import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { IconSymbol } from "./icon";

export interface EmptyStateProps {
  /** Material Symbols 图标名 */
  icon?: string;
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({
  icon = "inbox",
  title,
  description,
  action,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-stack-sm p-stack-lg text-center",
        "min-h-[200px] text-on-surface-variant",
        className,
      )}
    >
      <IconSymbol
        name={icon}
        size={40}
        weight={300}
        className="text-outline-variant"
      />
      <div className="font-h2 text-body-lg text-on-surface">{title}</div>
      {description && (
        <p className="font-body-sm text-body-sm text-on-surface-variant max-w-md">
          {description}
        </p>
      )}
      {action && <div className="mt-stack-sm">{action}</div>}
    </div>
  );
}
