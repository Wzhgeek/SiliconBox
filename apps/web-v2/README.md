# Silicon Sandbox Web v2

新一代前端，基于 `frontend-migration-logic-notes.md` 业务契约 + Material 3 暗色玻璃拟态视觉重构。

## 技术栈

- **构建**：Vite 7
- **框架**：React 19 + React Router 7
- **数据**：@tanstack/react-query 5
- **样式**：Tailwind CSS 4（CSS-first 主题）
- **基础组件**：Radix UI primitives
- **图标**：Material Symbols Outlined + Lucide React
- **图谱**：Cytoscape 3 + cose-bilkent / cola
- **动画**：Framer Motion
- **校验**：Zod

## 目录约定

```
src/
  api/                # 8 个 API 模块（Phase 1）
    client.ts         # request/upload/sse 基础封装
    projects.ts
    agents.ts
    simulations.ts
    reports.ts
    llm.ts
    scenarios.ts
    observability.ts
  components/
    ui/               # 基础 UI 原子（Phase 2）
    layout/           # AppLayout / SideNav / AppBar / Breadcrumb
    graph/            # GraphView / Cytoscape 封装
    project/          # 项目工作台 Tab 组件（Phase 4）
    scenarios/        # 场景控制面（Phase 5）
    llm/              # LLM 控制面（Phase 5）
  features/
    project/
      useProjectWorkspace.ts  # 业务状态机（Phase 4 核心）
      ProjectWorkspace.tsx
      tabs/
  pages/
    ProjectsPage.tsx
    ProjectDetailPage.tsx
    ScenariosPage.tsx
    LLMConfigPage.tsx
    LogsPage.tsx
  lib/
    utils.ts          # cn() 等工具
  styles/
  index.css           # Tailwind v4 @import + Material 3 主题
  main.tsx
  App.tsx
```

## 开发

```powershell
# 安装依赖
npm install

# 启动开发服务器（端口 3000，代理 /api/v1 → http://localhost:8000）
npm run dev

# 构建
npm run build
```

## 设计 Tokens

参见 `src/index.css` 的 `@theme` 块。所有颜色、字体、间距均通过 Tailwind v4 工具类直接使用：

- `bg-surface-container` / `text-on-surface` / `border-outline-variant`
- `font-display` / `font-data-mono` / `text-h1` / `text-body-sm`
- `p-margin` / `gap-gutter` / `space-y-stack-md`

## 业务不变量（务必遵守）

详见 `frontend-migration-logic-notes.md` 第 9 章。摘要：

1. API 前缀 `/api/v1`
2. 普通响应 `{ code, message, data }`，code !== 0 抛错
3. 抽取流式预览 ID ≠ 数据库 ID，`done` 后必须重拉
4. 仿真前必须有 Agent，没有则前端自动 init
5. 仿真推荐 `/simulations/stream`，报告问答推荐 `/chat/stream`
6. 演化图谱以每轮 `graph_snapshot` / round graph 为准
7. `mode` (fast/balanced/deep) 必须贯穿抽取/Agent/仿真/报告/问答
8. 场景编辑后已运行 run 不变（绑定快照版本）
