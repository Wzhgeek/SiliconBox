# Silicon Sandbox 前端能力扩展实现方案 v1.0

## 1. 文档目标

本文档用于说明：**在不改变当前前端开发风格的前提下，如何把后端已经实现的能力逐步接入到现有前端项目中。**

本文档聚焦以下功能：

1. 自定义文档导入、文档上传、文档详情、文档下载、文档预览
2. 项目管理
3. Dashboard
4. 图谱管理
5. Agent 高级能力
6. Simulation 高级能力
7. 报告系统

说明：

- 本方案只描述实现思路和前端结构，不修改后端接口。
- 本方案不推翻现有 UI 风格，不引入全新页面体系。
- 本方案默认继续使用当前技术栈：
  - Next.js App Router
  - client components
  - `src/lib/api.ts` 统一 API 封装

---

## 2. 现有前端风格约束

为了避免和当前开发风格脱节，本次扩展必须遵循以下原则：

- 保留当前深色主题与卡片式信息块
- 保留项目详情页作为主要工作台
- 保留左侧流程、右侧内容区的基本组织方式
- 新功能优先通过：
  - tab
  - 抽屉
  - 右侧详情面板
  - 弹窗
  来增加，而不是重做整套导航结构
- 优先复用现有组件的交互和样式语言

当前可复用的现有组件包括：

- `GraphView`
- `AgentsView`
- `SimulationView`
- `EntityDrawer`

---

## 3. 总体实施策略

本次扩展建议采用 **“API 层先行，组件增量扩展，项目详情页统一承载”** 的策略。

总体顺序：

1. 扩展 `src/lib/api.ts`
2. 补齐项目详情页 tab 和右侧工作区结构
3. 优先接入：
   - Dashboard
   - 文档管理
   - 报告系统
4. 再增强：
   - Agent 高级能力
   - Simulation 高级能力
   - 图谱管理

原因：

- Dashboard、文档、报告对现有后端能力的映射最直接
- Agent 和 Simulation 的高级能力较多，适合在基础工作台稳定后补强
- 图谱管理涉及较多表单与状态切换，宜放在后面接入

---

## 4. 功能模块设计

### 4.1 自定义文档导入 / 文档上传 / 文档详情 / 下载 / 预览

#### 目标

在项目详情页增加一个“文档工作区”，支持：

- 手动上传文档
- 导入 demo 文档
- 查看文档列表
- 查看文档详情
- 下载原始文档
- 在线预览文档

#### 不改变现有风格的实现方式

新增一个 `documents` tab，在项目详情页中作为一个标准内容区出现，不单独跳新页面。

布局建议：

- 顶部工具栏：
  - 上传按钮
  - 导入 demo 按钮
- 左侧文档列表
- 右侧文档详情 / 预览面板

#### 建议新增组件

- `DocumentManager.tsx`

可拆成子区域：

- 文档上传区
- 文档列表区
- 文档详情区
- 文档预览区

#### 需要接入的接口

- `POST /api/v1/projects/{project_id}/documents`
- `GET /api/v1/projects/{project_id}/documents`
- `GET /api/v1/projects/{project_id}/documents/{document_id}`
- `GET /api/v1/projects/{project_id}/documents/{document_id}/download`
- `GET /api/v1/projects/{project_id}/documents/{document_id}/preview`
- `POST /api/v1/projects/{project_id}/documents/import-demo`

#### 前端 API 层建议补齐的方法

- `uploadDocument(projectId, file, payload)`
- `getDocument(projectId, documentId)`
- `getDocumentDownloadUrl(projectId, documentId)`
- `getDocumentPreviewUrl(projectId, documentId)`

#### 交互说明

- 文本类文档：
  - 在右侧面板直接预览文本
- PDF 或二进制文档：
  - 使用预览接口打开 iframe 或新窗口
- 下载：
  - 不走复杂逻辑，直接使用下载 URL

---

### 4.2 项目管理

#### 目标

在现有项目详情页中增加项目管理能力：

- 编辑项目名称
- 编辑项目描述
- 更新项目状态
- 删除项目

#### 不改变现有风格的实现方式

保留当前项目详情页头部，仅在右上角增加：

- “编辑项目”按钮
- “删除项目”按钮

编辑采用轻量弹窗或抽屉，不新增独立设置页。

#### 需要接入的接口

- `GET /api/v1/projects/{project_id}`
- `PATCH /api/v1/projects/{project_id}`
- `DELETE /api/v1/projects/{project_id}`

#### 建议新增组件

- `ProjectSettingsDialog.tsx`

#### 交互说明

- 编辑：
  - 弹窗内直接修改 `name / description / status`
- 删除：
  - 二次确认后删除
  - 删除成功后跳转回项目列表页

---

### 4.3 Dashboard

#### 目标

把后端聚合好的 dashboard 数据直接展示出来，而不是由前端零散拼装。

#### 不改变现有风格的实现方式

在项目详情页新增 `dashboard` 作为默认 tab。

展示方式：

- 一排统计卡片
- 最近 simulation 概览卡
- 最近报告摘要卡
- 场景模板摘要卡

#### 需要接入的接口

- `GET /api/v1/projects/{project_id}/dashboard`

#### 需要展示的核心数据

- `counts`
- `graph_stats`
- `latest_run`
- `latest_round_summary`
- `latest_report_summary`
- `scenario_template`

#### 建议新增组件

- `DashboardView.tsx`

---

### 4.4 图谱管理

#### 目标

在现有图谱可视化基础上，增加管理能力：

- 查看静态图谱
- 手动新增节点
- 修改节点
- 删除节点
- 手动新增边
- 修改边
- 删除边
- 图谱同步
- 图节点直接转 Agent

#### 不改变现有风格的实现方式

保留现有 `GraphView` 作为主图，不重做。

在图谱 tab 中增加右侧管理面板：

- 节点列表
- 边列表
- 创建/编辑表单
- promote-to-agent 操作

#### 需要接入的接口

- `GET /api/v1/projects/{project_id}/graph`
- `POST /api/v1/projects/{project_id}/graph/sync`
- `POST /api/v1/projects/{project_id}/graph/nodes`
- `PATCH /api/v1/projects/{project_id}/graph/nodes/{node_id}`
- `DELETE /api/v1/projects/{project_id}/graph/nodes/{node_id}`
- `POST /api/v1/projects/{project_id}/graph/edges`
- `PATCH /api/v1/projects/{project_id}/graph/edges/{edge_id}`
- `DELETE /api/v1/projects/{project_id}/graph/edges/{edge_id}`
- `POST /api/v1/projects/{project_id}/graph/nodes/{node_id}/promote-to-agent`

#### 建议新增组件

- `GraphManager.tsx`

#### 建议实现方式

布局：

- 左：图谱画布
- 右：管理表单和节点/边列表

不建议一开始做复杂拖拽编辑，优先做：

- 列表 + 表单式管理

---

### 4.5 Agent 高级能力

#### 目标

在现有 Agent 列表基础上补齐：

- 单个 Agent 详情
- Agent memory
- Agent sessions
- 手动创建 Agent
- 修改 Agent
- 删除 Agent

#### 不改变现有风格的实现方式

保留当前 `AgentsView` 的卡片列表作为左侧列表。

增强为两栏结构：

- 左：Agent 列表
- 右：Agent 详情面板

#### 需要接入的接口

- `GET /api/v1/projects/{project_id}/agents`
- `GET /api/v1/projects/{project_id}/agents/{agent_id}`
- `GET /api/v1/projects/{project_id}/agents/{agent_id}/memory`
- `GET /api/v1/projects/{project_id}/agents/{agent_id}/sessions`
- `POST /api/v1/projects/{project_id}/agents`
- `PATCH /api/v1/projects/{project_id}/agents/{agent_id}`
- `DELETE /api/v1/projects/{project_id}/agents/{agent_id}`

#### 建议新增组件

- `AgentDetailPanel.tsx`
- `AgentEditorDialog.tsx`

#### 建议展示内容

Agent 详情面板建议展示：

- 基础信息
- `latest_state`
- `memory_view`
- `beliefs_view`
- `trajectory`
- `sessions`

其中 `sessions` 重点展示：

- `observation_summary`
- `belief_updates`
- `candidate_actions`
- `final_decision`
- `reflection_notes`

---

### 4.6 Simulation 高级能力

#### 目标

把当前 simulation 页增强为完整的推演工作台，支持：

- 查看完整 run
- 查看所有轮次
- 查看单轮详情
- 实时推演
- 动态图谱联动
- 多 Agent 联动分析

#### 不改变现有风格的实现方式

保留 `SimulationView`，但内部增加更多分区，而不是跳转新页面。

建议布局：

- 顶部：run 概览
- 左侧：轮次列表
- 中部：当前轮事件 / 状态
- 右侧：联动分析 / 动态图谱摘要

#### 需要接入的接口

- `POST /api/v1/projects/{project_id}/simulations`
- `POST /api/v1/projects/{project_id}/simulations/stream`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}/rounds`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}/rounds/{round_no}`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}/agent-interactions`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}/graph`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}/graph/rounds/{round_no}`

#### 建议新增组件

- `RoundTimeline.tsx`
- `SimulationStreamPanel.tsx`
- `AgentInteractionsPanel.tsx`
- 可选：`SimulationGraphPanel.tsx`

#### 建议模式

1. 回放模式

- 先取：
  - `getSimulation`
  - `getRounds`
  - `getRoundDetail`
- 用于稳定查看历史结果

2. 实时模式

- 使用 SSE：
  - `POST /simulations/stream`
- 用于动态演化展示

3. 联动分析模式

- 调用：
  - `GET /simulations/{run_id}/agent-interactions`
- 用于查看谁影响了谁、Agent 间联动关系

---

### 4.7 报告系统

#### 目标

前端支持：

- 生成报告
- 查看报告列表
- 查看报告详情
- 下载报告
- 基于报告聊天

#### 不改变现有风格的实现方式

在项目详情页增加 `reports` tab。

布局建议：

- 左：报告列表
- 中：报告详情
- 右：报告聊天

#### 需要接入的接口

- `POST /api/v1/projects/{project_id}/reports`
- `GET /api/v1/projects/{project_id}/reports`
- `GET /api/v1/projects/{project_id}/reports/{report_id}`
- `GET /api/v1/projects/{project_id}/reports/{report_id}/download`
- `POST /api/v1/projects/{project_id}/reports/{report_id}/chat`

#### 建议新增组件

- `ReportsView.tsx`
- `ReportDetailPanel.tsx`
- `ReportChatPanel.tsx`

#### 建议展示内容

报告详情可展示：

- 标题
- 类型
- 创建时间
- markdown 内容
- 结构化 sections（从 `report_json` 提取）

报告聊天建议：

- 右侧固定聊天区
- 支持多轮追问
- 显示 citations

---

## 5. 建议新增前端文件

> **仓库现状**：原 `apps/web`（Next）已从本仓库移除，前端统一在 **`silicon-sandbox-ui`**（Vite + React）维护。下列路径按该目录表达；落地时以现有 `src/pages/`、`src/components/` 划分为准。

为了尽量不动现有组件结构，建议新增以下文件：

- `silicon-sandbox-ui/src/components/DashboardView.tsx`
- `silicon-sandbox-ui/src/components/DocumentManager.tsx`
- `silicon-sandbox-ui/src/components/GraphManager.tsx`
- `silicon-sandbox-ui/src/components/AgentDetailPanel.tsx`
- `silicon-sandbox-ui/src/components/AgentEditorDialog.tsx`
- `silicon-sandbox-ui/src/components/AgentInteractionsPanel.tsx`
- `silicon-sandbox-ui/src/components/ReportsView.tsx`
- `silicon-sandbox-ui/src/components/ReportDetailPanel.tsx`
- `silicon-sandbox-ui/src/components/ReportChatPanel.tsx`
- `silicon-sandbox-ui/src/components/SimulationStreamPanel.tsx`

现有文件保留并增强：

- `silicon-sandbox-ui/src/lib/api.ts`
- `silicon-sandbox-ui/src/pages/ProjectDetailPage.tsx`（或等价路由页）
- `silicon-sandbox-ui/src/components/GraphView.tsx`
- `silicon-sandbox-ui/src/components/AgentsView.tsx`（若尚未拆分，可对应 Agents 相关区块）
- `silicon-sandbox-ui/src/components/SimulationView.tsx`

---

## 6. API 层扩展建议

当前前端首先需要做的是扩展 `src/lib/api.ts`，把后端已实现但前端未接的接口统一封装起来。

建议新增以下方法：

### 文档

- `uploadDocument`
- `getDocument`
- `getDocumentDownloadUrl`
- `getDocumentPreviewUrl`

### 项目

- `updateProject`
- `deleteProject`
- `getDashboard`

### 图谱

- `syncGraph`
- `createGraphNode`
- `updateGraphNode`
- `deleteGraphNode`
- `createGraphEdge`
- `updateGraphEdge`
- `deleteGraphEdge`
- `promoteGraphNodeToAgent`
- `getSimulationGraph`
- `getSimulationRoundGraph`

### Agent

- `getAgentDetail`
- `getAgentMemory`
- `getAgentSessions`
- `createAgent`
- `updateAgent`
- `deleteAgent`

### Simulation

- `getSimulationRounds`
- `getSimulationRound`
- `getAgentInteractions`
- `streamSimulation`

### 报告

- `createReport`
- `listReports`
- `getReport`
- `getReportDownloadUrl`
- `chatReport`

---

## 7. 项目详情页建议结构

当前项目详情页已经有流程区和内容区，本次扩展建议继续沿用。

建议将 tab 调整为：

- `dashboard`
- `documents`
- `graph`
- `timeline`
- `agents`
- `simulation`
- `reports`

其中：

- `dashboard` 作为默认 tab
- 左侧流程仍保留
- 右侧内容区根据 tab 切换组件

---

## 8. 推荐实施顺序

### 第一步：扩展 API 客户端

先补齐 `src/lib/api.ts`，这是后续全部工作的依赖。

### 第二步：接 Dashboard + 文档工作区

优先接入：

- Dashboard
- 文档上传/详情/下载/预览

原因：

- 后端接口已经稳定
- 页面价值高
- 风险低

### 第三步：接报告系统

接入：

- 报告生成
- 报告详情
- 报告聊天

原因：

- 报告系统是后端当前最有展示价值的一层

### 第四步：增强 Agent 和 Simulation

接入：

- Agent detail / memory / sessions
- rounds / round detail / SSE / interactions

### 第五步：接图谱管理

最后补：

- 图节点/图边 CRUD
- promote-to-agent
- graph sync

原因：

- 这部分管理表单相对更复杂
- 更适合在基础数据链路稳定后补齐

---

## 9. 当前方案结论

本方案的核心思想是：

- **不改变当前前端风格**
- **不推翻当前页面结构**
- **围绕项目详情页持续扩展**
- **优先把后端已实现能力真正接入前端**

也就是说，本方案不是一次前端重构，而是一次：

- 统一 API 层
- 逐步补 tab
- 增量加工作台能力

的扩展方案。

这样可以最大程度保证：

- 与现有前端风格一致
- 与现有代码结构一致
- 与当前后端能力直接对应

