import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import ProjectsPage from "./pages/ProjectsPage";
import ProjectDetailPage from "./pages/ProjectDetailPage";
import ScenariosPage from "./pages/ScenariosPage";
import LLMConfigPage from "./pages/LLMConfigPage";
import LogsPage from "./pages/LogsPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<Navigate to="/projects" replace />} />
          <Route path="projects" element={<ProjectsPage />} />
          <Route path="projects/:id" element={<ProjectDetailPage />} />
          <Route path="scenarios" element={<ScenariosPage />} />
          <Route path="llm" element={<LLMConfigPage />} />
          <Route path="logs" element={<LogsPage />} />
          <Route path="observability" element={<Navigate to="/logs" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
