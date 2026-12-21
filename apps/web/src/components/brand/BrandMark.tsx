import { cn } from "@/lib/utils";

/**
 * SiliconBox brand mark — a layered isometric cube (three stacked plates read
 * as one block). Signal blue on both themes, pure inline SVG, no network.
 */
export function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      className={cn("h-7 w-7 shrink-0", className)}
      aria-hidden="true"
      focusable="false"
    >
      {/* top face */}
      <path d="M16 2.6 28.4 9.8 16 17 3.6 9.8Z" className="fill-brand" />
      {/* left face (upper plate) */}
      <path d="M3.6 9.8 16 17v5.3L3.6 15.1Z" className="fill-brand" fillOpacity="0.58" />
      {/* right face (upper plate) */}
      <path d="M28.4 9.8 16 17v5.3l12.4-7.2Z" className="fill-brand" fillOpacity="0.82" />
      {/* lower plate — the layered read */}
      <path d="M3.6 17.4 16 24.7v5.2L3.6 22.7Z" className="fill-brand" fillOpacity="0.4" />
      <path d="M28.4 17.4 16 24.7v5.2l12.4-7.2Z" className="fill-brand" fillOpacity="0.66" />
      {/* plate seam */}
      <path
        d="M4.2 16.9 16 24 27.8 16.9"
        fill="none"
        className="stroke-background"
        strokeWidth="1.3"
        strokeLinejoin="round"
      />
      {/* top-face ridge highlight */}
      <path
        d="M16 5.6 24 10.2"
        fill="none"
        stroke="white"
        strokeOpacity="0.4"
        strokeWidth="1"
        strokeLinecap="round"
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
      <BrandMark className={cn("h-8 w-8", markClassName)} />
      <span className="flex min-w-0 flex-col leading-none">
        <span className="text-[19px] font-semibold leading-none tracking-[0.01em] text-foreground">
          硅基沙盒
        </span>
        {!compact && (
          <span className="mt-1.5 whitespace-nowrap font-mono text-[9px] font-medium uppercase tracking-[0.22em] text-muted-foreground">
            SILICONBOX
          </span>
        )}
      </span>
    </span>
  );
}
