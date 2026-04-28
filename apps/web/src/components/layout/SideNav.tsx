import { NavLink } from "react-router-dom";
import { IconSymbol } from "@/components/ui";
import { cn } from "@/lib/utils";

/**
 * 左侧固定导航。设计稿基线：!-- Simulation Engine --.txt line 127-180。
 *
 * 路由结构（与 notes 第 2 章对齐）：
 *   /projects          项目列表（默认重定向）
 *   /scenarios         场景控制面
 *   /llm               LLM 路由配置
 *   /logs              可观测性
 */

interface NavItem {
  to: string;
  icon: string;
  label: string;
  filled?: boolean;
}

const primaryItems: NavItem[] = [
  { to: "/projects", icon: "folder_open", label: "Projects" },
  { to: "/scenarios", icon: "view_quilt", label: "Scenarios" },
  { to: "/llm", icon: "psychology", label: "LLM Config" },
  { to: "/logs", icon: "monitoring", label: "Observability" },
];

const footerItems: NavItem[] = [
  { to: "/settings", icon: "settings", label: "Settings" },
];

export function SideNav() {
  return (
    <aside
      className={cn(
        "fixed left-0 top-0 h-screen w-64 z-40 flex flex-col",
        "border-r border-white/10 bg-surface-container-low/80 backdrop-blur-xl",
        "shadow-[0_8px_32px_0_rgba(0,0,0,0.4)]",
      )}
    >
      {/* Brand */}
      <div className="border-b border-white/5 mb-4 pb-4 px-6 pt-6">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-9 h-9 rounded-full bg-primary-container flex items-center justify-center text-on-primary-container">
            <IconSymbol name="memory" size={18} weight={500} />
          </div>
          <div>
            <h2 className="font-h2 text-body-lg tracking-tighter text-on-surface uppercase">
              Silicon Sandbox
            </h2>
            <p className="font-display text-[12px] tracking-tight text-primary-fixed-dim">
              Simulation Engine v2.0
            </p>
          </div>
        </div>
        <NavLink
          to="/projects"
          end
          className={cn(
            "w-full flex items-center justify-center gap-2 px-4 py-2 rounded-lg",
            "bg-primary/20 border border-primary/30 text-primary",
            "font-display text-body-sm tracking-tight hover:bg-primary/30 transition-colors",
          )}
        >
          <IconSymbol name="add" size={16} />
          New Project
        </NavLink>
      </div>

      {/* Nav */}
      <nav className="flex-1 flex flex-col gap-1 px-2 overflow-y-auto">
        {primaryItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 px-4 py-3 rounded-md transition-colors",
                "active:scale-[0.98] transition-transform",
                isActive
                  ? "text-primary bg-primary/10 border-r-2 border-primary"
                  : "text-on-surface-variant hover:bg-white/5 hover:text-on-surface",
              )
            }
          >
            {({ isActive }) => (
              <>
                <IconSymbol name={item.icon} size={20} filled={isActive} />
                <span className="font-display text-body-sm tracking-tight">{item.label}</span>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="mt-auto border-t border-white/5 p-2 flex flex-col gap-1">
        {footerItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 px-4 py-3 rounded-md transition-colors",
                "active:scale-[0.98] transition-transform",
                isActive
                  ? "text-primary bg-primary/10"
                  : "text-on-surface-variant hover:bg-white/5 hover:text-on-surface",
              )
            }
          >
            <IconSymbol name={item.icon} size={20} />
            <span className="font-display text-body-sm tracking-tight">{item.label}</span>
          </NavLink>
        ))}
      </div>
    </aside>
  );
}
