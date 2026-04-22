import { Outlet, NavLink, useLocation } from "react-router-dom";
import { useState } from "react";
import {
  Shield, Briefcase, Layers, Cpu, ScrollText,
  PanelLeftClose, PanelLeft,
} from "lucide-react";
import { Separator } from "@/components/ui/separator";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

const NAV = [
  { to: "/projects", label: "项目", icon: Briefcase },
  { to: "/scenarios", label: "场景", icon: Layers },
  { to: "/llm", label: "LLM 配置", icon: Cpu },
  { to: "/logs", label: "日志", icon: ScrollText },
] as const;

export default function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const location = useLocation();

  const breadcrumb = (() => {
    const seg = location.pathname.split("/").filter(Boolean);
    const labels: Record<string, string> = {
      projects: "项目", scenarios: "场景", llm: "LLM 配置", logs: "日志", observability: "日志",
    };
    return seg.map((s, i) => ({
      label: labels[s] || s.slice(0, 8),
      path: "/" + seg.slice(0, i + 1).join("/"),
    }));
  })();

  return (
    <TooltipProvider delayDuration={200}>
      <div className="flex h-screen overflow-hidden">
        {/* Sidebar */}
        <aside
          className={cn(
            "flex flex-col border-r border-border bg-card shrink-0 transition-all duration-200",
            collapsed ? "w-14" : "w-56",
          )}
        >
          {/* Logo */}
          <div className="flex items-center gap-2.5 px-3 h-12 shrink-0">
            <Shield className="w-5 h-5 text-emerald-500 shrink-0" />
            {!collapsed && (
              <span className="text-sm font-semibold tracking-tight truncate">
                Silicon Sandbox
              </span>
            )}
          </div>

          <Separator />

          {/* Nav */}
          <nav className="flex-1 py-2 px-1.5 space-y-0.5 overflow-y-auto">
            {NAV.map(({ to, label, icon: Icon }) => {
              const active = location.pathname.startsWith(to);
              const link = (
                <NavLink
                  key={to}
                  to={to}
                  className={cn(
                    "flex items-center gap-2.5 px-2.5 py-2 rounded-md text-sm transition-colors relative",
                    active
                      ? "text-foreground bg-secondary"
                      : "text-muted-foreground hover:text-foreground hover:bg-secondary/50",
                  )}
                >
                  {active && (
                    <div className="absolute left-0 top-1/2 -translate-y-1/2 w-[3px] h-4 rounded-r bg-emerald-500" />
                  )}
                  <Icon className="w-4 h-4 shrink-0" />
                  {!collapsed && <span className="truncate">{label}</span>}
                </NavLink>
              );
              if (collapsed) {
                return (
                  <Tooltip key={to}>
                    <TooltipTrigger asChild>{link}</TooltipTrigger>
                    <TooltipContent side="right">{label}</TooltipContent>
                  </Tooltip>
                );
              }
              return link;
            })}
          </nav>

          {/* Collapse toggle */}
          <div className="px-1.5 pb-2">
            <button
              onClick={() => setCollapsed(!collapsed)}
              className="flex items-center gap-2 px-2.5 py-2 w-full rounded-md text-muted-foreground hover:text-foreground hover:bg-secondary/50 text-sm transition-colors"
            >
              {collapsed ? <PanelLeft className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
              {!collapsed && <span>收起</span>}
            </button>
          </div>
        </aside>

        {/* Main area */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Top breadcrumb bar */}
          <header className="h-10 shrink-0 border-b border-border flex items-center px-4 gap-1.5 text-xs text-muted-foreground">
            {breadcrumb.map((crumb, i) => (
              <span key={crumb.path} className="flex items-center gap-1.5">
                {i > 0 && <span className="text-border">/</span>}
                <NavLink
                  to={crumb.path}
                  className={cn(
                    i === breadcrumb.length - 1
                      ? "text-foreground font-medium"
                      : "hover:text-foreground transition-colors",
                  )}
                >
                  {crumb.label}
                </NavLink>
              </span>
            ))}
          </header>

          {/* Page content */}
          <main className="flex-1 overflow-y-auto">
            <Outlet />
          </main>
        </div>
      </div>
    </TooltipProvider>
  );
}
