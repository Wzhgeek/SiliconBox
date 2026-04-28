import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export interface SpinnerProps {
  size?: number;
  className?: string;
  label?: string;
}

export function Spinner({ size = 16, className, label }: SpinnerProps) {
  return (
    <span className={cn("inline-flex items-center gap-2 text-on-surface-variant", className)}>
      <Loader2 className="animate-spin" size={size} aria-hidden />
      {label && <span className="font-body-sm text-body-sm">{label}</span>}
    </span>
  );
}
