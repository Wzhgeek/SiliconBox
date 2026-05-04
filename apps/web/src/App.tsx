import { Suspense, lazy } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import LandingPage from "./pages/LandingPage";

const ProjectsPage = lazy(() => import("./pages/ProjectsPage"));
const ProjectDetailPage = lazy(() => import("./pages/ProjectDetailPage"));
const ScenariosPage = lazy(() => import("./pages/ScenariosPage"));
const LLMConfigPage = lazy(() => import("./pages/LLMConfigPage"));
const LogsPage = lazy(() => import("./pages/LogsPage"));

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<RouteLoadingFallback />}>
        <Routes>
          {/* 独立产品落地页（无侧边栏 / 无面包屑） */}
          <Route path="/" element={<LandingPage />} />

          {/* 工作台：统一布局 */}
          <Route element={<AppLayout />}>
            <Route path="projects" element={<ProjectsPage />} />
            <Route path="projects/:id" element={<ProjectDetailPage />} />
            <Route path="scenarios" element={<ScenariosPage />} />
            <Route path="llm" element={<LLMConfigPage />} />
            <Route path="logs" element={<LogsPage />} />
            <Route path="observability" element={<Navigate to="/logs" replace />} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

function RouteLoadingFallback() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background">
      <div className="rounded-xl border border-border bg-card px-4 py-3 text-sm text-muted-foreground shadow-sm">
        页面加载中...
      </div>
    </div>
  );
}
