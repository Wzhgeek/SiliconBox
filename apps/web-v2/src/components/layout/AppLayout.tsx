import { Outlet } from "react-router-dom";
import { SideNav } from "./SideNav";

/**
 * 全局布局：左侧固定 SideNav (w-64) + 主内容区 (ml-64)。
 * 顶部 AppBar 由各 Page 自行渲染（因为标题/步骤/actions 不同）。
 */
export function AppLayout() {
  return (
    <div className="min-h-screen flex bg-background text-on-surface">
      <SideNav />
      <main className="flex-1 ml-64 flex flex-col min-h-screen relative">
        {/* Page 自渲染 TopAppBar（fixed），所以这里留 pt-16 给主内容 */}
        <div className="flex-1 pt-16">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
