---
inclusion: auto
---

# Silicon Sandbox 项目上下文

## 产品定位
Silicon Sandbox 是一个智能沙盘模拟平台，用于复杂事件分析和未来演化推演。
第一阶段聚焦两个 Demo 场景：案件推理沙盘、社会舆情推演沙盘。

## 技术栈

### 后端（apps/api/）
- API：FastAPI 0.116.1 (Python 3.11)
- ORM：SQLAlchemy 2.0.43 + Pydantic Settings 2.10.1
- 数据库：PostgreSQL 15 (psycopg 3.2.9) + Neo4j 5.28.2（Docker 部署）
- LLM 推演：LangGraph 0.6.6 + LangChain-OpenAI 0.3.33
- 抽取：RuleExtractor（已实现，含实体去重）、LLMExtractor（已实现）
- 端口：API 8000, PostgreSQL 5432, Neo4j 7687/7474

### 前端（apps/web/）
- 框架：Next.js 15 + React 19 + TypeScript
- 图谱可视化：Cytoscape.js
- 样式：Tailwind CSS 4
- 图标：lucide-react
- API 代理：Next.js rewrite → http://127.0.0.1:8000
- SSE 直连：SSE_BASE → http://127.0.0.1:8000/api/v1（绕过代理避免超时）

### LLM 配置（.env）
- LLM_API_KEY：大模型 API 密钥
- LLM_MODEL：模型名称（如 deepseek-chat）
- LLM_BASE_URL：API 基础地址（如 https://api.deepseek.com）
- 通过 app/core/config.py 的 Settings 类读取

## 数据库
projects, documents, jobs, entities, relationships, agents,
simulation_runs, world_states, timeline_events, hypothesis_branches,
interventions, reports, report_chats,
scenario_definitions, scenario_role_templates, scenario_rule_configs,
scenario_interaction_templates, scenario_graph_policies, scenario_report_templates,
scenario_config_errors, llm_call_traces, simulation_run_metrics,
llm_providers, llm_models, llm_routing_policies

## 前端组件结构（apps/web/src/）

### 页面
- `app/page.tsx` — 首页
- `app/projects/page.tsx` — 项目列表
- `app/projects/[id]/page.tsx` — 项目详情工作台（主页面）

### 项目详情页 Tab 系统
左侧：6 步流程（导入材料 → 抽取图谱 → 初始化角色 → 运行模拟 → 干预分支 → 生成报告）
右侧 Tab：dashboard | documents | graph | timeline | agents | simulation | sim-graph | report
- dashboard 和 documents 始终可见
- 其他 tab 按流程步骤完成后解锁
- 进入已有项目时自动恢复历史步骤状态（根据 ProjectDetail 统计字段 + dashboard API）

### 组件清单
- `DashboardView.tsx` — 项目仪表盘（统计卡片 + 最新推演/报告/场景摘要）
- `DocumentManager.tsx` — 文档管理（上传/列表/详情/预览/下载）
- `GraphView.tsx` — 图谱可视化（Cytoscape）+ 管理面板（同步/新增节点/新增边）+ 推演图谱轮次切换
- `AgentsView.tsx` — Agent 列表 + 详情面板（轨迹/记忆/会话）+ 创建/删除 Agent
- `SimulationView.tsx` — 流式推演（SSE）+ 轮次导航 + 事件详情 + Agent 交互矩阵 + 干预实验 + 分支列表
- `ReportView.tsx` — 报告列表/详情/生成/下载 + 报告对话（LLM 问答）
- `EntityDrawer.tsx` — 实体详情抽屉

## API 客户端（src/lib/api.ts）

### 已封装的全部接口
项目：listProjects, getProject, createProject, updateProject, deleteProject
文档：listDocuments, getDocument, uploadDocument, getDocumentDownloadUrl, getDocumentPreviewUrl, importDemo
抽取：extract
图谱：getGraph, listEntities, getTimeline, syncGraph, createGraphNode, updateGraphNode, deleteGraphNode, createGraphEdge, updateGraphEdge, deleteGraphEdge, promoteNodeToAgent
Agent：initAgents, listAgents, createAgent, updateAgent, deleteAgent, getAgentDetail, getAgentMemory, getAgentSessions, getAgentInteractions
模拟：createSimulation, getSimulation, listRounds, getRound, getSimulationGraph, getSimulationRoundGraph, streamSimulation
干预：createIntervention, applyIntervention, listInterventions, listBranches
仪表盘：getDashboard
报告：createReport, listReports, getReport, getReportDownloadUrl, chatReport

## API 路由

### 项目与文档（/api/v1/projects）
- POST/GET /projects — 创建/列表项目
- GET /projects/{id} — 项目详情（含统计计数）
- GET /projects/{id}/dashboard — 项目仪表盘
- PATCH /projects/{id} — 更新项目
- DELETE /projects/{id} — 删除项目
- POST /projects/{id}/documents — 上传文档（支持 md/txt/json/pdf）
- GET /projects/{id}/documents — 文档列表
- GET /projects/{id}/documents/{doc_id} — 文档详情
- GET /projects/{id}/documents/{doc_id}/download — 下载
- GET /projects/{id}/documents/{doc_id}/preview — 预览
- POST /projects/{id}/documents/import-demo — 导入 Demo（含去重：同名同类型不重复导入）

### 抽取与图谱
- POST /projects/{id}/extract — 触发抽取（含实体按 name 去重）
- GET /projects/{id}/entities — 实体列表
- GET /projects/{id}/graph — 静态图谱（优先 Neo4j）
- POST /projects/{id}/graph/sync — 同步到 Neo4j
- POST/PATCH/DELETE /projects/{id}/graph/nodes/{node_id} — 节点 CRUD
- POST/PATCH/DELETE /projects/{id}/graph/edges/{edge_id} — 边 CRUD
- POST /projects/{id}/graph/nodes/{node_id}/promote-to-agent — 节点转 Agent
- GET /projects/{id}/timeline — 时间线事件

### Agent
- POST /projects/{id}/agents/init — 自动初始化
- GET/POST /projects/{id}/agents — 列表/创建
- GET/PATCH/DELETE /projects/{id}/agents/{agent_id} — 详情/更新/删除
- GET /projects/{id}/agents/{agent_id}/memory — 记忆视图
- GET /projects/{id}/agents/{agent_id}/sessions — 会话记录

### 模拟推演
- POST /projects/{id}/simulations — 同步推演
- POST /projects/{id}/simulations/stream — SSE 流式推演
- GET /projects/{id}/simulations/{run_id} — 推演详情
- GET /projects/{id}/simulations/{run_id}/rounds — 轮次列表
- GET /projects/{id}/simulations/{run_id}/rounds/{round_no} — 单轮详情
- GET /projects/{id}/simulations/{run_id}/graph — 推演图谱
- GET /projects/{id}/simulations/{run_id}/graph/rounds/{round_no} — 单轮图谱
- GET /projects/{id}/simulations/{run_id}/agent-interactions — Agent 交互矩阵

### 干预与分支
- POST /projects/{id}/interventions — 创建干预
- GET /projects/{id}/interventions — 干预列表
- POST /projects/{id}/interventions/{id}/apply — 应用干预
- GET /projects/{id}/branches — 分支列表

### 报告
- POST /projects/{id}/reports — 生成报告
- GET /projects/{id}/reports — 报告列表
- GET /projects/{id}/reports/{report_id} — 报告详情
- GET /projects/{id}/reports/{report_id}/download — 下载（支持 ?format=json）
- POST /projects/{id}/reports/{report_id}/chat — 报告对话（LLM + 规则降级）

### LLM 控制面板（/api/v1/llm/）
- GET/POST/PATCH/DELETE /llm/providers — LLM 供应商管理
- GET/POST/PATCH/DELETE /llm/models — 模型管理
- GET/POST/PATCH/DELETE /llm/routing-policies — 路由策略管理
- GET /llm/resolve — 解析当前路由

### 场景控制面板（/api/v1/scenarios/）
- GET/POST/PATCH/DELETE /scenarios — 场景定义 CRUD
- GET /scenarios/{id}/validate — 场景校验
- POST /scenarios/{id}/publish — 发布场景
- 子资源：roles, rules, interactions, graph-policies, report-templates

### 可观测性（/api/v1/observability/）
- GET /observability/llm-calls — LLM 调用追踪列表
- GET /observability/llm-calls/{trace_id} — 单条追踪详情
- GET /observability/simulations/{run_id}/metrics — 推演运行指标
- GET /observability/scenario-errors — 场景配置错误

## 核心业务流程
1. 创建项目 → 选择场景类型（case_reasoning / social_opinion）
2. 导入材料 → 上传自定义文档或一键导入 Demo（含去重）
3. 自动抽取 → 实体（按 name 去重）、关系、事件写入 PostgreSQL
4. 展示图谱 → Cytoscape 可视化 + 节点/边管理
5. 初始化 Agent → 从实体生成角色 + 手动创建/删除
6. 运行模拟 → LLM 驱动的多轮离散事件推演（SSE 流式展示思考过程）
7. 干预实验 → 注入变量重新推演，生成分支世界线
8. 输出报告 → 结构化报告 + Markdown + 报告对话

## 推演引擎关键特性

### 终止条件（TerminationEngine）
- max_rounds_reached：达到最大轮次
- no_valid_actions：无有效动作
- no_new_information：信息增益不足（仅在跑过半数轮次后生效）
- goal_reached：目标指标达标
- 场景适配器自定义终止条件

### 流式推演日志展示
SSE 事件类型及前端展示：
- simulation_started → 推演启动
- round_started → 轮次开始 + 世界状态
- decision_results → 每个 Agent 的思考过程（选择动作、候选列表、反思笔记）
- round_completed → 轮次完成 + 图谱变化 + 叙事摘要
- simulation_completed → 推演完成统计
- simulation_result → 结果保存

## RuleExtractor 实体抽取规则
- 人名匹配：`(?<![一-龥])([一-龥]{1,2}某)` 排除上下文碎片
- 角色前缀提取：`(证人|学生|保安|室友|同学|实验员|秘书|经理|老师|教授)([一-龥]{1,2}某)`
- 合并策略：角色前缀人名合并到基础人名，补充 role_hint
- 抽取服务层按 entity name 二次去重

## 编码规范
- 后端代码在 apps/api/ 目录
- 前端代码在 apps/web/src/ 目录
- SQL 脚本在 sql/ 目录
- 设计文档在 plan/ 目录
- API 文档在 api_doc/ 目录
- 中文注释，英文代码命名
- LLM 调用必须有 fallback 降级机制
- 降级回答不缓存，确保下次重试 LLM
