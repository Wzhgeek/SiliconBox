# SiliconBox Web

唯一持续演进的前端工作台。一个项目页贯穿「导入材料 → 抽取图谱 → 初始化角色 → 仿真推演 → 报告交付」全链路，并提供「可信」页回看记录完整性、哈希、模型调用与引用映射。视觉方向是「决策智能仪器」：暖纸色、墨色衬线标题、单一翡翠绿强调、细线与档案式排版。

## 技术栈

- **构建**：Vite 7（端口 3001，代理 `/api/v1` 到后端）
- **框架**：React 19 + React Router 7
- **数据**：@tanstack/react-query 5
- **样式**：Tailwind CSS 3.4（经典 PostCSS 流水线）+ CSS 变量主题 token
- **基础组件**：Radix UI primitives + shadcn/ui 风格封装（`src/components/ui/`）
- **图标**：Lucide React
- **图谱**：Cytoscape 3 + cose-bilkent 布局
- **Toast**：sonner（统一封装在 `@/lib/errors`）
- **表单 / 校验**：react-hook-form + Zod
- **Markdown**：react-markdown + remark-gfm
- **图表**：Recharts

## 目录约定

```
src/
  main.tsx             # 入口：挂载 ErrorBoundary + Toaster + ConfirmHost + QueryClientProvider
  App.tsx              # 路由树与 AppLayout
  index.css            # Tailwind v3 三件套 + CSS 变量主题 token

  lib/
    api.ts             # 全部 REST/SSE 封装：request() / extractStream / streamSimulation(signal) / chatReportStream(signal)
    errors.ts          # 错误统一处理：parseApiError / formatApiError / toastApiError + STATUS_HINTS
    confirm.tsx        # 产品化确认弹框：confirm() API + ConfirmHost（中央挂载一次）
    query-client.ts    # React Query 客户端配置
    utils.ts           # cn() / formatDate / truncateText 等通用工具

  hooks/
    useProjectDetail.ts           # 项目工作台核心状态机（Step/Tab/SSE abort/首屏分层加载等）
    use-toast.ts                  # 兼容旧 shadcn toast API
    queries/
      useProject.ts               # useProject/useDocuments/useEntities/useAgents/useGraph/useTimeline/useSimulationRuns/useReports

  pages/               # 驱动 URL 的高层页面
    ProjectsPage.tsx
    ProjectDetailPage.tsx         # 8 个 Tab：overview/graph/agents/evolution/history/reports/timeline/trust
    ScenariosPage.tsx
    LLMConfigPage.tsx
    LogsPage.tsx

  components/
    ErrorBoundary.tsx             # 全局异常兑底
    GraphView.tsx                 # Cytoscape 3 封装（复位按钮/悬停知识卡/渐次加载动画/ResizeObserver 节流）
    ChatMarkdown.tsx              # 报告问答 Markdown 渲染
    ExtractionProgress.tsx
    layout/                       # AppLayout（可折叠侧栏 + 移动端 Sheet）等
    brand/                        # BrandMark / DecisionInstrument / RouteLoading
    theme/                        # ThemeProvider
    ui/                           # shadcn/ui 风格基础元素（button/card/dialog/select/tabs 等）
    project/                      # 项目详情 Tab 内容
      OverviewTab.tsx / GraphTab.tsx / AgentsTab.tsx / EvolutionTab.tsx
      HistoryTab.tsx / ReportsTab.tsx / TimelineTab.tsx / TrustTab.tsx / StepPanel.tsx
      PromoteModal.tsx / constants.ts / utils.tsx
    llm/                          # 供应商品牌头像 / 模型卡 等
    scenario/                     # 场景编辑器4块子资源（角色模板/规则/互动/报告）

  types/
    ...
```

### 全局基础设施

在 `main.tsx` 中统一挂载三件套，不随路由切换卸载：

- `<ErrorBoundary>`：捕获渲染层异常，提供刷新兑底。
- `<Toaster />`（sonner）：所有 `toastApiError()` / `toast.success()` 的渲染宿主。
- `<ConfirmHost />`：全局 `confirm(opts)` API 的实体，支持 `danger`、`affectedItems` 列表、`requireText` 二次确认（输入 DELETE 才触发）。

## 开发

```powershell
# 安装依赖
npm install

# 启动开发服务器（端口 3001；vite.config.ts 中代理 /api/v1 到后端）
npm run dev

# 类型检查 + 生产构建
npm run build

# Lint（ESLint 9 flat config）
npm run lint
```

默认后端代理目标在 `vite.config.ts` 的 `server.proxy` 中配置；修改时同时留意 `/api/v1` 前缀与后端路由一致。

受保护 API 默认需要密钥。手动启动时设置 `VITE_API_KEY`（与后端 `APP_API_KEY` 相同）；使用根目录 `./start-dev.sh` 时脚本会自动注入。不要把真实密钥提交到仓库。

## 设计 Tokens

所有颜色 / 圆角 / 字体 token 定义在 `src/index.css` 中，以 HSL 分量的 CSS 变量形式出现（`--background`、`--foreground`、`--primary` …），由 `tailwind.config.js` 映射为 Tailwind 工具类：

- 背景 / 文本：`bg-background` / `bg-card` / `bg-muted` / `text-foreground` / `text-muted-foreground`
- 边框 / 持久化：`border-border` / `border-input` / `ring-ring`
- 语义色：`bg-primary` / `bg-destructive` / `bg-accent`
- 圆角：`rounded-md` / `rounded-lg` / `rounded-xl`

## 业务不变量（务必遵守）

1. API 前缀 `/api/v1`。
2. 普通响应 `{ code, message, data }`，`code !== 0` 时抛 `API <status>: <body>` 格式的错误，由 `@/lib/errors` 的 `parseApiError()` 统一解析为人类可读提示。
3. 抽取流式预览 ID ≠ 数据库 ID：`done` 后必须重拉 `/entities`、`/graph`、`/timeline`，预览阶段仅用于动画进度。
4. 仿真前必须有 Agent；没有则前端会自动执行角色初始化（在 StepPanel 中可见这一步）。
5. SSE：仿真走 `/simulations/stream`，报告问答走 `/reports/:rid/chat/stream`。两者均支持 `AbortSignal`，在项目切换 / 组件卸载 / 新发消息时主动 abort。
6. 演化图谱：以每轮 `graph_snapshot` 或 `/simulations/:rid/graph/rounds/:n` 返回的 round graph 为准，不要直接改造主图谱。
7. `mode` (fast/balanced/deep) 必须贯穿抽取 / Agent / 仿真 / 报告 / 问答 5 个环节。
8. 场景编辑后已运行的 run 不变（绑定快照版本，由后端保证）。

## 质量关卡

- `npm run lint`：ESLint 9 flat config + `typescript-eslint` + `eslint-plugin-react-hooks` + `eslint-plugin-react-refresh`，当前零错误零警告。
- `npm run build`：先跑 `tsc -b` 再跑 `vite build`，TS 严格模式必须全绿。
- 新增页面 / Hook 时，错误交由 `toastApiError()` 或 `formatApiError()` 处理，销毁性操作走 `confirm()`（切勿直接用 `window.confirm` 和 `toast.error(String(e))`）。
