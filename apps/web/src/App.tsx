import { Suspense, lazy } from "react";
import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { ArrowRight } from "lucide-react";
import AppLayout from "./components/layout/AppLayout";
import LandingPage from "./pages/LandingPage";
import { RouteLoading } from "./components/brand/RouteLoading";
import { Button } from "./components/ui/button";

const ProjectsPage = lazy(() => import("./pages/ProjectsPage"));
const ProjectDetailPage = lazy(() => import("./pages/ProjectDetailPage"));
const ScenariosPage = lazy(() => import("./pages/ScenariosPage"));
const LLMConfigPage = lazy(() => import("./pages/LLMConfigPage"));
const LogsPage = lazy(() => import("./pages/LogsPage"));
const IndustryProjectsPage = lazy(() => import("./pages/IndustryProjectsPage"));
const IndustryWorkbenchPage = lazy(() => import("./pages/IndustryWorkbenchPage"));
const ReportsPage = lazy(() => import("./pages/ReportsPage"));
const GraphPage = lazy(() => import("./pages/GraphPage"));

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<RouteLoading fullPage />}>
        <Routes>
          {/* 独立产品落地页（无侧边栏 / 无面包屑） */}
          <Route path="/" element={<LandingPage />} />

          {/* 工作台：统一布局 */}
          <Route element={<AppLayout />}>
            <Route path="projects" element={<ProjectsPage />} />
            <Route path="projects/:id" element={<ProjectDetailPage />} />
            <Route path="industry" element={<IndustryProjectsPage />} />
            <Route path="projects/:id/industry" element={<IndustryWorkbenchPage />} />
            <Route path="scenarios" element={<ScenariosPage />} />
            <Route path="llm" element={<LLMConfigPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="graph" element={<GraphPage />} />
            <Route path="logs" element={<LogsPage />} />
            <Route path="observability" element={<Navigate to="/logs" replace />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

/**
 * 404 — kept inside the workspace shell so sidebar navigation stays available.
 * Right-hand panel is a blueprint canvas with a 404 stamp.
 */
function NotFoundPage() {
  const { pathname } = useLocation();

  return (
    <div className="relative flex min-h-full items-center overflow-hidden">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-blueprint opacity-50 mask-fade-radial"
      />

      <div className="relative mx-auto grid w-full max-w-[1160px] gap-10 px-5 py-14 sm:px-8 lg:grid-cols-12 lg:gap-10 lg:px-10 lg:py-20">
        <div className="lg:col-span-7">
          <p className="bp-kicker flex items-center gap-2.5">
            <span aria-hidden="true" className="h-px w-6 bg-primary" />
            404 · Page not found
          </p>

          <h1 className="mt-5 text-[30px] font-semibold leading-[1.2] tracking-[-0.01em] text-foreground sm:text-[40px]">
            这条路径不在图纸上。
          </h1>

          <p className="mt-4 max-w-xl text-[15px] leading-[1.9] text-muted-foreground">
            你访问的地址不存在，或者页面已经移动。回到项目总览继续推演，或者从首页重新开始。
          </p>

          <p className="mt-5 inline-flex max-w-full items-center gap-2.5 rounded-sm border border-border bg-card px-3 py-1.5 font-mono text-[11px] text-muted-foreground">
            <span className="shrink-0 uppercase tracking-[0.16em] text-muted-foreground/70">
              path
            </span>
            <span aria-hidden="true" className="h-3 w-px shrink-0 bg-border" />
            <span className="truncate">{pathname}</span>
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Button
              asChild
              size="lg"
              className="h-11 rounded-md px-5 text-[13.5px]"
            >
              <Link to="/projects">
                返回项目总览
                <ArrowRight className="ml-1 h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
            <Button
              asChild
              variant="outline"
              size="lg"
              className="h-11 rounded-md border-border bg-transparent px-5 text-[13.5px]"
            >
              <Link to="/">返回产品首页</Link>
            </Button>
          </div>
        </div>

        <div
          className="hidden lg:col-span-5 lg:flex lg:items-center"
          aria-hidden="true"
        >
          <div className="bp-canvas relative mx-auto w-full max-w-[360px] p-6">
            <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.18em] text-[#A9C3EA]">
              <span>SiliconBox · Blueprint</span>
              <span>No. 000</span>
            </div>
            <p className="bp-num mt-8 text-[96px] font-semibold leading-none text-white">
              404
            </p>
            <div className="mt-6 space-y-2.5">
              <div className="h-px w-full bg-white/15" />
              <div className="flex items-center gap-3">
                <span className="h-2 w-10 shrink-0 rounded-[1px] bg-[#8FB4FF]/70" />
                <span className="h-2 flex-1 rounded-[1px] bg-white/10" />
              </div>
              <div className="flex items-center gap-3">
                <span className="h-2 w-10 shrink-0 rounded-[1px] bg-[#8FB4FF]/70" />
                <span className="h-2 w-4/5 rounded-[1px] bg-white/10" />
              </div>
              <div className="flex items-center gap-3">
                <span className="h-2 w-10 shrink-0 rounded-[1px] bg-[#8FB4FF]/70" />
                <span className="h-2 w-2/3 rounded-[1px] bg-white/10" />
              </div>
            </div>
            <p className="mt-7 font-mono text-[10px] uppercase tracking-[0.16em] text-[#A9C3EA]">
              项目总览 · 工业推演 · 报告中心 · 图谱洞察
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
