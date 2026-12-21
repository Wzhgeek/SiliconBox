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
 * The right-hand "record lookup sheet" is purely decorative.
 */
function NotFoundPage() {
  const { pathname } = useLocation();

  return (
    <div className="relative flex min-h-full items-center overflow-hidden">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-blueprint opacity-50 mask-fade-radial"
      />

      <div className="relative mx-auto grid w-full max-w-[1160px] gap-12 px-5 py-16 sm:px-8 lg:grid-cols-12 lg:gap-10 lg:px-10 lg:py-20">
        <div className="lg:col-span-7">
          <p className="editorial-kicker flex items-center gap-2.5">
            <span aria-hidden="true" className="h-px w-6 bg-brand" />
            Error 404 · Page not found
          </p>

          <p
            aria-hidden="true"
            className="mt-6 font-serif text-[84px] font-semibold leading-[0.85] tracking-[-0.04em] text-brand sm:text-[116px]"
          >
            404
          </p>

          <h1 className="mt-6 font-serif text-[30px] leading-[1.2] tracking-[-0.015em] sm:text-[40px]">
            这条路径，没有可核对记录。
          </h1>

          <p className="mt-4 max-w-xl text-[15px] leading-[1.9] text-muted-foreground">
            你访问的地址不存在，或者页面已经被移动。手上的工作不受影响——回到项目工作台，或者从产品首页重新开始。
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
              className="h-11 rounded-sm px-5 text-[13.5px]"
            >
              <Link to="/projects">
                返回项目工作台
                <ArrowRight className="ml-1 h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
            <Button
              asChild
              variant="outline"
              size="lg"
              className="h-11 rounded-sm border-border bg-transparent px-5 text-[13.5px]"
            >
              <Link to="/">返回产品首页</Link>
            </Button>
          </div>
        </div>

        <div
          className="hidden lg:col-span-5 lg:flex lg:items-center"
          aria-hidden="true"
        >
          <div className="relative mx-auto w-full max-w-[340px]">
            <div className="absolute -bottom-3 -right-3 h-full w-full border border-border" />
            <div className="relative border border-border bg-card p-6 shadow-instrument">
              <div className="flex items-center justify-between font-mono text-[9.5px] uppercase tracking-[0.2em] text-muted-foreground">
                <span>Record lookup</span>
                <span>No. 000</span>
              </div>

              <div className="mt-6 space-y-4">
                <div className="h-px w-full bg-border" />
                <div className="flex items-center gap-3">
                  <div className="h-2 w-12 shrink-0 bg-muted-foreground/25" />
                  <div className="h-2 flex-1 bg-muted-foreground/15" />
                </div>
                <div className="flex items-center gap-3">
                  <div className="h-2 w-12 shrink-0 bg-muted-foreground/25" />
                  <div className="h-2 w-4/5 bg-muted-foreground/15" />
                </div>
                <div className="flex items-center gap-3">
                  <div className="h-2 w-12 shrink-0 bg-muted-foreground/25" />
                  <div className="h-2 w-2/3 bg-muted-foreground/15" />
                </div>
                <div className="h-px w-full bg-border" />
                <div className="flex items-center gap-3">
                  <div className="h-2 w-12 shrink-0 bg-muted-foreground/25" />
                  <div className="h-2 w-1/2 bg-brand/40" />
                </div>
              </div>

              <div className="mt-8 inline-flex -rotate-2 border-2 border-brand/60 px-3 py-2 font-mono text-[10.5px] uppercase tracking-[0.22em] text-brand">
                No record found
              </div>

              <div className="mt-6 flex items-center justify-between border-t border-border pt-3 font-mono text-[9px] uppercase tracking-[0.16em] text-muted-foreground">
                <span>SiliconBox</span>
                <span>Unverified</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
