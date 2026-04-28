import { Slot } from "@radix-ui/react-slot";
import { forwardRef, type ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export type ButtonVariant =
  | "primary"
  | "secondary"
  | "tertiary"
  | "ghost"
  | "outline"
  | "destructive";

export type ButtonSize = "sm" | "md" | "lg" | "icon";

const baseStyles =
  "inline-flex items-center justify-center gap-2 font-label-caps text-label-caps " +
  "transition-colors disabled:pointer-events-none disabled:opacity-50 " +
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 " +
  "active:scale-[0.98] select-none whitespace-nowrap";

const variantStyles: Record<ButtonVariant, string> = {
  primary:
    "bg-primary text-on-primary hover:bg-primary-fixed-dim shadow-[0_0_12px_rgba(173,198,255,0.2)]",
  secondary:
    "bg-secondary-container/30 text-secondary-fixed border border-secondary/30 hover:bg-secondary-container/50",
  tertiary:
    "bg-tertiary-container/20 text-tertiary border border-tertiary-container/50 hover:bg-tertiary-container/40",
  ghost:
    "bg-transparent text-on-surface-variant hover:bg-white/5 hover:text-on-surface",
  outline:
    "bg-surface text-on-surface border border-outline-variant hover:bg-surface-bright",
  destructive:
    "bg-error-container/30 text-error border border-error/30 hover:bg-error-container/50",
};

const sizeStyles: Record<ButtonSize, string> = {
  sm: "h-7 px-2.5 rounded text-[11px]",
  md: "h-9 px-3.5 rounded",
  lg: "h-11 px-5 rounded-lg text-body-sm",
  icon: "h-9 w-9 rounded",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  asChild?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant = "primary", size = "md", asChild = false, ...props },
  ref,
) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp
      ref={ref}
      className={cn(baseStyles, variantStyles[variant], sizeStyles[size], className)}
      {...props}
    />
  );
});
