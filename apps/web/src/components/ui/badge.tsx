import { forwardRef, type HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export type BadgeVariant =
  | "primary"
  | "secondary"
  | "tertiary"
  | "error"
  | "outline"
  | "success"
  | "warning";

const variantStyles: Record<BadgeVariant, string> = {
  primary:
    "bg-primary/20 text-primary border border-primary/30",
  secondary:
    "bg-secondary-container/30 text-secondary-fixed border border-secondary/30",
  tertiary:
    "bg-tertiary-container/20 text-tertiary border border-tertiary-container/50",
  error:
    "bg-error-container/30 text-error border border-error/30",
  outline:
    "bg-transparent text-on-surface-variant border border-outline-variant",
  success:
    "bg-secondary-fixed-dim/20 text-secondary-fixed border border-secondary-fixed-dim/30",
  warning:
    "bg-tertiary-fixed-dim/20 text-tertiary-fixed border border-tertiary-fixed-dim/30",
};

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export const Badge = forwardRef<HTMLSpanElement, BadgeProps>(function Badge(
  { className, variant = "primary", ...props },
  ref,
) {
  return (
    <span
      ref={ref}
      className={cn(
        "inline-flex items-center gap-1 px-2 py-0.5 rounded font-label-caps text-[11px] uppercase tracking-wider",
        variantStyles[variant],
        className,
      )}
      {...props}
    />
  );
});
