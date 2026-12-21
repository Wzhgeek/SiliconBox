import { cn } from "@/lib/utils";

/**
 * Brand mark: a "decision ledger" frame with evidence lines, a routing
 * bracket and one emerald node — the instrument's single signal colour.
 * Pure inline SVG (inherits currentColor), safe in light and dark.
 */
export function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      className={cn("h-7 w-7 shrink-0", className)}
      aria-hidden="true"
      focusable="false"
    >
      <rect
        x="2.5"
        y="2.5"
        width="27"
        height="27"
        rx="1.25"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.25"
        vectorEffect="non-scaling-stroke"
      />
      <path
        d="M8 10.25h8.75M8 16h8.75M8 21.75h4.75"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="square"
        vectorEffect="non-scaling-stroke"
      />
      <path
        d="M17.5 10.25 22.25 16l-4.75 5.75"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.25"
        opacity="0.55"
        vectorEffect="non-scaling-stroke"
      />
      <rect
        x="23.6"
        y="13.15"
        width="5.2"
        height="5.2"
        transform="rotate(45 26.2 15.75)"
        className="fill-brand"
      />
    </svg>
  );
}

export function BrandLockup({
  className,
  markClassName,
  compact = false,
}: {
  className?: string;
  markClassName?: string;
  compact?: boolean;
}) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <BrandMark className={cn("h-7 w-7", markClassName)} />
      <span className="flex min-w-0 flex-col leading-none">
        <span className="font-serif text-[20px] font-semibold leading-none tracking-[-0.01em] text-foreground">
          SiliconBox
        </span>
        {!compact && (
          <span className="mt-1.5 whitespace-nowrap font-mono text-[8.5px] font-medium uppercase tracking-[0.22em] text-muted-foreground">
            Decision Instrument
          </span>
        )}
      </span>
    </span>
  );
}
