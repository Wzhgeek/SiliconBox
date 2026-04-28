import { Routes, Route, Navigate } from "react-router-dom";

/**
 * Phase 0 占位 App。
 * Phase 3 会替换为完整的 AppLayout + 5 个路由。
 */
export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/projects" replace />} />
      <Route
        path="*"
        element={
          <div className="min-h-screen flex flex-col items-center justify-center gap-4 p-8">
            <h1 className="font-display text-display tracking-tight text-on-surface">
              Silicon Sandbox
            </h1>
            <p className="font-body-sm text-on-surface-variant">
              Phase 0 工程骨架已就绪。等待后续 Phase 1-6 落地。
            </p>
            <div className="font-data-mono text-data-mono text-primary-fixed-dim mt-4 px-4 py-2 rounded border border-outline-variant/40 bg-surface-container/60">
              vite v7 · react 19 · tailwind v4 · react-router v7 · react-query v5
            </div>
          </div>
        }
      />
    </Routes>
  );
}
