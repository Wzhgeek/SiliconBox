import { Suspense, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Briefcase,
  ChevronRight,
  Cpu,
  Factory,
  FileText,
  Layers,
  Menu,
  Moon,
  Network,
  PanelLeft,
  PanelLeftClose,
  ScrollText,
  Sun,
} from "lucide-react";
import { useTheme } from "@/components/theme/ThemeProvider";
import { BrandLockup, BrandMark } from "@/components/brand/BrandMark";
import { RouteLoading } from "@/components/brand/RouteLoading";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

const SIDEBAR_STORAGE_KEY = "siliconbox:sidebar-collapsed";

const NAV_GROUPS = [
  {
    title: "工作区",
    en: "Workspace",
    items: [
      { to: "/projects", label: "项目总览", icon: Briefcase },
      { to: "/industry", label: "工业推演", icon: Factory },
      { to: "/scenarios", label: "场景库", icon: Layers },
    ],
  },
  {
    title: "决策资产",
    en: "Assets",
    items: [
      { to: "/reports", label: "报告中心", icon: FileText },
      { to: "/graph", label: "图谱洞察", icon: Network },
    ],
  },
  {
    title: "管理",
    en: "Admin",
    items: [
      { to: "/llm", label: "模型路由", icon: Cpu },
      { to: "/logs", label: "运行日志", icon: ScrollText },
    ],
  },
] as const;

const SEGMENT_LABELS: Record<string, string> = {
  projects: "项目总览",
  industry: "工业推演",
  scenarios: "场景库",
  reports: "报告中心",
  graph: "图谱洞察",
  llm: "模型路由",
  logs: "运行日志",
  observability: "运行日志",
  studio: "材料建模",
  impact: "影响链路",
  lab: "方案推演",
  decisions: "行动复盘",
  trust: "可信度",
};

const NOT_FOUND_LABEL = "未找到页面";

function buildCrumbs(pathname: string): { label: string; to: string }[] {
  const segments = pathname.split("/").filter(Boolean);
  if (segments.length === 0) return [{ label: NOT_FOUND_LABEL, to: "/" }];
  const crumbs: { label: string; to: string }[] = [];
  let acc = "";
  segments.forEach((segment, index) => {
    acc += `/${segment}`;
    let label: string;
    if (index === 0) {
      label = SEGMENT_LABELS[segment] ?? NOT_FOUND_LABEL;
    } else if (segments[0] === "projects" && index === 1) {
      label = "项目详情";
    } else if (segments[0] === "projects" && index === 2 && segment === "industry") {
      label = "工业推演";
    } else {
      label = SEGMENT_LABELS[segment] ?? "详情";
    }
    crumbs.push({ label, to: acc });
  });
  return crumbs;
}

function isItemActive(to: string, pathname: string, navLinkActive: boolean) {
  if (to === "/projects") {
    return navLinkActive && !/\/industry(\/|$)/.test(pathname);
  }
  if (to === "/industry") {
    return navLinkActive || /\/industry(\/|$)/.test(pathname);
  }
  return navLinkActive;
}

function NavItems({
  collapsed = false,
  onNavigate,
}: {
  collapsed?: boolean;
  onNavigate?: () => void;
}) {
  const { pathname } = useLocation();
  return (
    <nav aria-label="主导航" className="flex flex-col gap-5">
      {NAV_GROUPS.map((group, groupIndex) => (
        <div key={group.title}>
          {collapsed ? (
            groupIndex > 0 && (
              <div
                aria-hidden="true"
                className="mx-auto mb-4 h-px w-6 bg-border"
              />
            )
          ) : (
            <p className="mb-2 flex items-baseline justify-between px-3">
              <span className="text-[11px] font-semibold tracking-[0.08em] text-muted-foreground">
                {group.title}
              </span>
              <span
                aria-hidden="true"
                className="font-mono text-[9px] uppercase tracking-[0.16em] text-muted-foreground/60"
              >
                {group.en}
              </span>
            </p>
          )}
          <div className="flex flex-col gap-1">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      "group relative flex h-10 items-center rounded-md text-[13.5px] transition-colors duration-150",
                      collapsed ? "justify-center px-0" : "gap-3 px-3",
                      isItemActive(item.to, pathname, isActive)
                        ? "bg-brand-soft font-medium text-primary"
                        : "text-muted-foreground hover:bg-muted hover:text-foreground",
                    )
                  }
                >
                  {({ isActive }) => {
                    const active = isItemActive(item.to, pathname, isActive);
                    return (
                      <>
                        {active && (
                          <span
                            aria-hidden="true"
                            className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-sm bg-primary"
                          />
                        )}
                        <Icon
                          className={cn(
                            "h-4 w-4 shrink-0",
                            active
                              ? "text-primary"
                              : "text-muted-foreground group-hover:text-foreground",
                          )}
                          aria-hidden="true"
                        />
                        {collapsed ? (
                          <span className="sr-only">{item.label}</span>
                        ) : (
                          <span className="truncate">{item.label}</span>
                        )}
                      </>
                    );
                  }}
                </NavLink>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );
}

function NavItemsWithTooltips({
  collapsed = false,
  onNavigate,
}: {
  collapsed?: boolean;
  onNavigate?: () => void;
}) {
  const { pathname } = useLocation();
  if (!collapsed) return <NavItems onNavigate={onNavigate} />;
  return (
    <nav aria-label="主导航" className="flex flex-col gap-5">
      {NAV_GROUPS.map((group, groupIndex) => (
        <div key={group.title}>
          {groupIndex > 0 && (
            <div aria-hidden="true" className="mx-auto mb-4 h-px w-6 bg-border" />
          )}
          <div className="flex flex-col gap-1">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <Tooltip key={item.to} delayDuration={100}>
                  <TooltipTrigger asChild>
                    <NavLink
                      to={item.to}
                      onClick={onNavigate}
                      aria-label={item.label}
                      className={({ isActive }) =>
                        cn(
                          "group relative flex h-10 items-center justify-center rounded-md transition-colors duration-150",
                          isItemActive(item.to, pathname, isActive)
                            ? "bg-brand-soft text-primary"
                            : "text-muted-foreground hover:bg-muted hover:text-foreground",
                        )
                      }
                    >
                      {({ isActive }) => (
                        <>
                          {isItemActive(item.to, pathname, isActive) && (
                            <span
                              aria-hidden="true"
                              className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-sm bg-primary"
                            />
                          )}
                          <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span className="sr-only">{item.label}</span>
                        </>
                      )}
                    </NavLink>
                  </TooltipTrigger>
                  <TooltipContent side="right">{item.label}</TooltipContent>
                </Tooltip>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );
}

function ProductPromise({ className }: { className?: string }) {
  return (
    <div className={cn("border-l-2 border-primary pl-3", className)}>
      <p className="text-[12.5px] font-medium leading-relaxed text-foreground">
        规则推演 · 证据回看 · 行动复盘
      </p>
      <p className="mt-0.5 text-[11.5px] leading-relaxed text-muted-foreground">
        方案比较 · 记录可追溯 · 行动可复盘
      </p>
    </div>
  );
}

export default function AppLayout() {
  const location = useLocation();
  const { theme, toggleTheme } = useTheme();
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    if (typeof window === "undefined") return false;
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === "1";
    } catch {
      return false;
    }
  });
  const [mobileOpen, setMobileOpen] = useState(false);

  const crumbs = buildCrumbs(location.pathname);

  const toggleCollapsed = () => {
    const next = !collapsed;
    setCollapsed(next);
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, next ? "1" : "0");
    } catch {
      /* storage may be unavailable (private mode); state still works */
    }
  };

  const themeLabel = theme === "dark" ? "切换为日间模式" : "切换为夜间模式";

  return (
    <TooltipProvider delayDuration={200}>
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[80] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:text-primary-foreground"
      >
        跳到主要内容
      </a>

      <div className="flex h-screen overflow-hidden bg-background text-foreground">
        {/* ── Desktop sidebar ───────────────────────────────────────────── */}
        <aside
          id="app-sidebar"
          className={cn(
            "relative hidden shrink-0 flex-col border-r border-border bg-sidebar transition-[width] duration-200 lg:flex",
            collapsed ? "w-[72px]" : "w-[232px]",
          )}
        >
          <div
            className={cn(
              "flex h-16 shrink-0 items-center border-b border-border",
              collapsed ? "justify-center px-2" : "px-4",
            )}
          >
            <Link
              to="/"
              aria-label="硅基沙盒首页"
              title={collapsed ? "硅基沙盒 · 首页" : undefined}
              className="rounded-sm focus-visible:outline-offset-4"
            >
              {collapsed ? (
                <BrandMark className="h-8 w-8" />
              ) : (
                <BrandLockup />
              )}
            </Link>
          </div>

          {!collapsed && (
            <div className="px-4 pt-5">
              <ProductPromise />
            </div>
          )}

          <div
            className={cn(
              "flex-1 overflow-y-auto overflow-x-hidden pb-4",
              collapsed ? "px-2.5 pt-5" : "px-3 pt-6",
            )}
          >
            <NavItemsWithTooltips collapsed={collapsed} />
          </div>

          <div className="border-t border-border p-2.5">
            <button
              type="button"
              onClick={toggleCollapsed}
              aria-label={collapsed ? "展开侧栏" : "收起侧栏"}
              aria-expanded={!collapsed}
              aria-controls="app-sidebar"
              title={collapsed ? "展开侧栏" : undefined}
              className={cn(
                "flex h-9 w-full items-center gap-2.5 rounded-md px-2.5 text-[12px] text-muted-foreground transition-colors hover:bg-muted hover:text-foreground",
                collapsed && "justify-center px-0",
              )}
            >
              {collapsed ? (
                <PanelLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
              ) : (
                <PanelLeftClose
                  className="h-4 w-4 shrink-0"
                  aria-hidden="true"
                />
              )}
              {!collapsed && <span>收起侧栏</span>}
            </button>
          </div>
        </aside>

        {/* ── Mobile / tablet navigation drawer ─────────────────────────── */}
        <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
          <SheetContent
            side="left"
            className="flex w-[19.5rem] max-w-[88vw] flex-col gap-0 border-r border-border bg-sidebar p-0 sm:max-w-[19.5rem]"
          >
            <SheetTitle className="sr-only">工作台导航</SheetTitle>
            <SheetDescription className="sr-only">
              在工作区、决策资产与管理入口之间切换。
            </SheetDescription>

            <div className="flex h-16 shrink-0 items-center border-b border-border px-5 pr-12">
              <Link
                to="/"
                onClick={() => setMobileOpen(false)}
                aria-label="硅基沙盒首页"
                className="rounded-sm focus-visible:outline-offset-4"
              >
                <BrandLockup />
              </Link>
            </div>

            <div className="px-5 pt-5">
              <ProductPromise />
            </div>

            <div className="flex-1 overflow-y-auto px-3 pb-4 pt-6">
              <NavItems onNavigate={() => setMobileOpen(false)} />
            </div>

            <div className="border-t border-border px-5 py-4">
              <p className="text-[11px] leading-relaxed text-muted-foreground">
                硅基沙盒 · 工业推演工作台
                <br />
                方案比较 · 记录可追溯 · 行动可复盘
              </p>
            </div>
          </SheetContent>
        </Sheet>

        {/* ── Workspace column ──────────────────────────────────────────── */}
        <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
          <header className="flex h-14 shrink-0 items-center gap-2.5 border-b border-border bg-background px-4 sm:px-5 lg:gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="打开导航菜单"
              aria-haspopup="dialog"
              aria-expanded={mobileOpen}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border bg-card text-foreground transition-colors hover:bg-accent lg:hidden"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>

            <Link
              to="/"
              aria-label="硅基沙盒首页"
              className="flex min-w-0 items-center gap-2 rounded-sm lg:hidden"
            >
              <BrandMark className="h-6 w-6 shrink-0" />
              <span className="truncate text-[17px] font-semibold leading-none tracking-[0.01em]">
                硅基沙盒
              </span>
            </Link>

            <nav
              aria-label="面包屑"
              className="hidden min-w-0 items-center md:flex"
            >
              <ol className="flex min-w-0 items-center gap-1.5 text-[12.5px]">
                {crumbs.map((crumb, index) => {
                  const isLast = index === crumbs.length - 1;
                  return (
                    <li
                      key={`${crumb.to}-${index}`}
                      className="flex min-w-0 items-center gap-1.5"
                    >
                      {index > 0 && (
                        <ChevronRight
                          className="h-3.5 w-3.5 shrink-0 text-muted-foreground/60"
                          aria-hidden="true"
                        />
                      )}
                      {isLast ? (
                        <span
                          aria-current="page"
                          className="truncate font-medium text-foreground"
                        >
                          {crumb.label}
                        </span>
                      ) : (
                        <Link
                          to={crumb.to}
                          className="truncate text-muted-foreground transition-colors hover:text-foreground"
                        >
                          {crumb.label}
                        </Link>
                      )}
                    </li>
                  );
                })}
              </ol>
            </nav>

            <div className="ml-auto flex shrink-0 items-center gap-2">
              <span
                aria-hidden="true"
                className="hidden items-center gap-1.5 pr-1 font-mono text-[9px] uppercase tracking-[0.18em] text-muted-foreground xl:flex"
              >
                <span className="h-1.5 w-1.5 rounded-sm bg-primary" />
                工业推演工作台
              </span>
              <button
                type="button"
                onClick={toggleTheme}
                aria-label={themeLabel}
                title={themeLabel}
                className="relative inline-flex h-9 w-9 items-center justify-center rounded-md border border-border bg-card text-foreground transition-colors hover:bg-accent"
              >
                <Sun
                  className={cn(
                    "h-4 w-4 transition-all",
                    theme === "dark" && "rotate-90 scale-0",
                  )}
                  aria-hidden="true"
                />
                <Moon
                  className={cn(
                    "absolute h-4 w-4 transition-all",
                    theme === "light"
                      ? "-rotate-90 scale-0"
                      : "rotate-0 scale-100",
                  )}
                  aria-hidden="true"
                />
              </button>
            </div>
          </header>

          <main
            id="main-content"
            tabIndex={-1}
            className="relative flex-1 overflow-y-auto bg-background focus:outline-none"
          >
            <Suspense fallback={<RouteLoading />}>
              <Outlet />
            </Suspense>
          </main>
        </div>
      </div>
    </TooltipProvider>
  );
}
