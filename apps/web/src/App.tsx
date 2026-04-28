import { Routes, Route, Navigate } from "react-router-dom";
import { AppLayout } from "@/components/layout";
import ProjectsPage from "@/pages/ProjectsPage";
import ProjectDetailPage from "@/pages/ProjectDetailPage";
import ScenariosPage from "@/pages/ScenariosPage";
import LLMConfigPage from "@/pages/LLMConfigPage";
import LogsPage from "@/pages/LogsPage";
import NotFoundPage from "@/pages/NotFoundPage";

/**
 * 全局路由：左侧 SideNav 固定，5 个主路由分别挂在 AppLayout 下。
 *
 * 路由约定（与 frontend-migration-logic-notes.md 第 2 章一致，避免业务跳转失效）：
 *   /              → 重定向到 /projects
 *   /projects      项目列表
 *   /projects/:id  项目工作台
 *   /scenarios     场景控制面
 *   /llm           LLM 路由配置
 *   /logs          可观测性
 */
export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Navigate to="/projects" replace />} />
        <Route path="projects" element={<ProjectsPage />} />
        <Route path="projects/:id" element={<ProjectDetailPage />} />
        <Route path="scenarios" element={<ScenariosPage />} />
        <Route path="llm" element={<LLMConfigPage />} />
        <Route path="logs" element={<LogsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
