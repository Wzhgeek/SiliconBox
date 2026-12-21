/**
 * Shared route-level loading state. Used as the global Suspense fallback and
 * inside AppLayout so lazy route changes keep the shell (sidebar/topbar) stable.
 */
export function RouteLoading({ fullPage = false }: { fullPage?: boolean }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={
        fullPage
          ? "min-h-screen bg-background px-5 py-10 sm:px-8"
          : "px-5 py-8 sm:px-8 lg:px-10"
      }
    >
      <div className="mx-auto w-full max-w-[1200px]">
        <div className="h-2 w-24 animate-pulse rounded-sm bg-muted" />
        <div className="mt-5 h-8 w-52 animate-pulse rounded-sm bg-muted" />
        <div className="mt-3 h-3 w-72 max-w-full animate-pulse rounded-sm bg-muted/70" />
        <div className="mt-8 grid gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="bg-card p-5">
              <div className="flex items-center justify-between">
                <div className="h-2.5 w-16 animate-pulse rounded-sm bg-muted" />
                <div className="h-4 w-12 animate-pulse rounded-sm bg-muted/70" />
              </div>
              <div className="mt-5 h-5 w-3/4 animate-pulse rounded-sm bg-muted" />
              <div className="mt-4 space-y-2">
                <div className="h-2.5 w-full animate-pulse rounded-sm bg-muted/70" />
                <div className="h-2.5 w-5/6 animate-pulse rounded-sm bg-muted/70" />
              </div>
              <div className="mt-6 flex items-center gap-2 border-t border-border pt-3">
                <div className="h-2.5 w-24 animate-pulse rounded-sm bg-muted/60" />
                <div className="ml-auto h-6 w-6 animate-pulse rounded-sm bg-muted/60" />
              </div>
            </div>
          ))}
        </div>
      </div>
      <span className="sr-only">页面加载中…</span>
    </div>
  );
}
