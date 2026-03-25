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
- 抽取：RuleExtractor（已实现）、LLMExtractor（待实现）
- 端口：API 8000, PostgreSQL 5432, Neo4j 7687/7474

### 前端（apps/web/）
- 框架：Next.js 15 + React 19 + TypeScript
- 图谱可视化：Cytoscape.js
- 时间线：vis-timeline（规划中）
- 3D 场景：Three.js（规划中）
- 样式：Tailwind CSS 4
- 图标：lucide-react

### LLM 配置（.env）
- LLM_API_KEY：大模型 API 密钥
- LLM_MODEL：模型名称（如 deepseek-chat）
- LLM_BASE_URL：API 基础地址（如 https://api.deepseek.com/v1）
- 通过 app/core/config.py 的 Settings 类读取

## 数据库（14 张核心表）
projects, documents, jobs, entities, relationships, agents,
simulation_runs, world_states, timeline_events, hypothesis_branches,
interventions, reports, scenario_templates, report_chats

## API 路由（/api/v1/projects）

### 项目与文档
- POST/GET /projects — 创建/列表项目
- GET /projects/{id} — 项目详情（含统计：entity/relationship/agent/run/branch/intervention 计数）
- GET /projects/{id}/dashboard — 项目仪表盘（聚合统计、图谱概况、最新推演摘要、最新报告、场景模板）
- PATCH /projects/{id} — 更新项目（名称、描述、状态）
- DELETE /projects/{id} — 删除项目
- POST /projects/{id}/documents — 上传文档
- GET /projects/{id}/documents — 文档列表
- GET /projects/{id}/documents/{doc_id} — 文档详情
- GET /projects/{id}/documents/{doc_id}/download — 下载原始文件
- GET /projects/{id}/documents/{doc_id}/preview — 预览（txt/md/json 文本，pdf 内联）
- POST /projects/{id}/documents/import-demo — 导入 Demo 数据

### 抽取与图谱
- POST /projects/{id}/extract — 触发实体/关系/事件抽取
- GET /projects/{id}/entities — 实体列表
- GET /projects/{id}/graph — 基础知识图谱（优先读 Neo4j）
- POST /projects/{id}/graph/sync — PostgreSQL → Neo4j 同步
- POST /projects/{id}/graph/nodes — 创建图谱节点
- PATCH /projects/{id}/graph/nodes/{node_id} — 更新节点
- DELETE /projects/{id}/graph/nodes/{node_id} — 删除节点
- POST /projects/{id}/graph/edges — 创建图谱边
- PATCH /projects/{id}/graph/edges/{edge_id} — 更新边
- DELETE /projects/{id}/graph/edges/{edge_id} — 删除边
- GET /projects/{id}/timeline — 时间线事件

### Agent
- POST /projects/{id}/agents/init — 从实体初始化 Agent
- GET /projects/{id}/agents — Agent 列表
- GET /projects/{id}/agents/{agent_id} — Agent 详情（含 entity_name、latest_state、memory_view、beliefs_view、trajectory 轨迹）
- GET /projects/{id}/agents/{agent_id}/memory — Agent 记忆视图（memory_view + beliefs_view + latest_state）
- GET /projects/{id}/agents/{agent_id}/sessions — Agent 会话记录（逐轮 observation、belief_updates、candidate_actions、final_decision、reflection）
- POST /projects/{id}/agents — 手动创建 Agent
- PATCH /projects/{id}/agents/{agent_id} — 更新 Agent
- DELETE /projects/{id}/agents/{agent_id} — 删除 Agent
- POST /projects/{id}/graph/nodes/{node_id}/promote-agent — 将图谱节点提升为 Agent（GraphService.promote_node_to_agent）

### 模拟推演
- POST /projects/{id}/simulations — 创建并运行模拟（同步）
- POST /projects/{id}/simulations/stream — 流式推演（SSE）
- GET /projects/{id}/simulations/{run_id} — 推演详情（含 round_summaries）
- GET /projects/{id}/simulations/{run_id}/rounds — 轮次列表（含 round_summaries）
- GET /projects/{id}/simulations/{run_id}/rounds/{round_no} — 单轮详情（含 summary）
- GET /projects/{id}/simulations/{run_id}/graph — 推演图谱（含动态边、事件节点、graph_explanation）
- GET /projects/{id}/simulations/{run_id}/graph/rounds/{round_no} — 单轮图谱
- GET /projects/{id}/simulations/{run_id}/interactions — Agent 交互矩阵（interaction_matrix + influence_edges + agent_compare）

### 干预与分支
- POST /projects/{id}/interventions — 创建干预
- GET /projects/{id}/interventions — 干预列表
- POST /projects/{id}/interventions/{id}/apply — 应用干预
- GET /projects/{id}/branches — 分支列表

### 报告系统（report_service.py）
- POST /projects/{id}/reports — 创建报告（基于 run_id 聚合推演数据、图谱、分支、干预，生成结构化 JSON + Markdown）
- GET /projects/{id}/reports — 报告列表
- GET /projects/{id}/reports/{report_id} — 报告详情
- GET /projects/{id}/reports/{report_id}/download — 下载报告 Markdown
- POST /projects/{id}/reports/{report_id}/chat — 报告对话（LLM 问答，降级为规则匹配）
- 报告 JSON 结构：executive_summary、round_overview、key_turning_points、agent_analysis、graph_evolution_analysis、intervention_branch_analysis、risks_uncertainties、evidence_index

## 核心业务流程
1. 创建项目 → 选择场景类型（case_reasoning / social_opinion）
2. 导入材料 → 上传或一键导入 Demo 数据
3. 自动抽取 → 实体、关系、事件写入 PostgreSQL
4. 展示图谱 → Cytoscape 可视化
5. 初始化 Agent → 从实体生成角色（含 action_space、goals、traits）
6. 运行模拟 → LLM 驱动的多轮离散事件推演
7. 干预实验 → 注入变量重新推演，生成分支世界线
8. 输出报告 → 因果链、干预建议


## LLM Agent 决策管线（apps/api/app/agents/）

### 架构概览
基于 LangGraph StateGraph 构建的 Agent 决策管线，每个 Agent 每轮独立执行：
```
observe → update_beliefs → plan_actions → (条件) reflect_and_score → END
```
- 条件分支：当 candidate_actions 非空时进入 reflect_and_score
- LLM 调用失败时自动降级为规则引擎（fallback_rule）

### 核心模块

#### contracts.py — LLM 输出结构
- `PlannedAction`：单个动作（action_type, reason, confidence, target_entity_id 等）
- `PlanActionsOutput`：plan_actions 节点的 LLM 输出（candidate_actions 列表）
- `ReflectionOutput`：reflect 节点的 LLM 输出（selected_action_type, summary, rationale, priority/risk_score）

#### llm_client.py — LLM 调用封装
- `get_agent_llm()`：返回 ChatOpenAI 实例（读取 settings.llm_api_key/model/base_url）
- `invoke_structured_json_with_raw()`：调用 LLM 并解析 JSON 输出为 Pydantic 模型
- 支持从 markdown 代码块中提取 JSON

#### context_builder.py — Agent 上下文构建
- `build_agent_context(agent, world_state, recent_events, intervention_context)`
- 构建 AgentContext：包含 memory_trace、observation、persona、action_space 等
- memory_trace 从 world_state.agent_states 中提取历史状态

#### prompts.py — 中文提示词模板
- `build_plan_actions_prompt()`：角色扮演 + 场景描述 + 动作空间 → 输出 JSON
- `build_reflection_prompt()`：评估候选动作 → 选择最优 + 评分
- `build_action_reason()`：按角色类型生成动作原因描述

#### nodes/ — LangGraph 节点实现
- `observe`：汇总观察信息（可见事件数、指标、干预状态、记忆）
- `update_beliefs`：更新信念列表（干预检测、压力变化、知识扩展）
- `plan_actions`：LLM 生成候选动作，失败时降级为规则（取 action_space 前两个）
- `reflect_and_score`：LLM 评估并选择最优动作，失败时按 confidence 排序

## 推演引擎（apps/api/app/simulation/）

### 架构概览
SimulationOrchestrator 编排多轮推演，每轮执行：
```
DecisionEngine.plan → RuleEngine.filter → EventEngine.generate → StateUpdater.update → BranchEngine.evaluate
```

### 核心模块

#### schemas.py — 数据结构（dataclass）
- `SimulationRunConfig`：推演配置（scenario_type, max_rounds, branch_threshold 等）
- `WorldStateSnapshot`：世界状态快照（agent_states, entity_states, metrics, relationship_deltas）
- `AgentContext`：Agent 决策上下文
- `Observation`：Agent 观察（visible_events, local_metrics, intervention_hints）
- `CandidateAction`：候选动作（含 decision_source: llm_deepseek / fallback_rule）
- `DecisionResult`：决策结果（含 llm_raw_plan, llm_raw_reflection）
- `RuleCheckResult`：规则过滤结果
- `TimelineEventPayload`：事件载荷（含完整 LLM 决策链路信息）
- `BranchCandidate` / `BranchEvaluationResult`：分支评估
- `SimulationStepResult`：单轮结果

#### orchestrator.py — 推演编排器
- 初始化世界状态（按场景类型设置不同指标）
- 每轮：决策 → 规则过滤 → 生成事件 → 更新状态 → 评估分支
- 支持 event_callback 实时推送每轮进度（用于 SSE 流式响应）
- 生成 WorldState / TimelineEvent / HypothesisBranch ORM 对象

#### decision_engine.py — 决策引擎
- 为每个 Agent 构建上下文并调用 LangGraph Agent 图
- 解析 graph_result 中的 candidate_actions 和 final_decision
- 按 reflection 结果提升被选中动作的 confidence

#### rule_engine.py — 规则引擎
- 验证动作合法性：action_space 检查、knowledge_scope 检查
- 场景特定规则：witness 未准备好不能 speak、suspect 窗口期后不能 hide
- 去重：同一 Agent 同一动作类型只保留一个
- 配额：同一角色类型每轮最多 2 个动作

#### event_engine.py — 事件生成引擎
- 将 accepted_actions 转换为 TimelineEvent
- 事件描述包含：决策总结、决策理由、优先级/风险评分
- payload_json 包含完整 LLM 决策链路（raw_plan, raw_reflection）

#### state_updater.py — 状态更新器
- 更新全局指标：investigation_progress, suspicion_score, tension_level 等
- 更新 Agent 状态：pressure_level, knowledge_score, last_actions
- 更新实体状态：exposure_score
- 生成 relationship_deltas（信任/压力变化）

#### branch_engine.py — 分支评估引擎
- 干预触发：有 intervention_context 时生成干预分支
- 阈值触发：舆情场景 attention_level 超标 / 案件场景 suspicion_score 超标
- 每轮最多生成 2 个分支候选

## 推演图谱服务（simulation_graph_service.py）
- 基础图谱 + 推演动态边（relationship_deltas）+ 事件节点
- 支持按 run 或按 round 查询
- 事件节点通过 involves 边关联到实体
- metadata 包含 graph_explanation：source_of_truth、includes_judge_updates、node/edge_type_counts
- 支持 judge 节点（graph_judge 生成的客观节点）

## 图谱服务（graph_service.py）
- GraphService：Neo4j 图谱 CRUD + PostgreSQL 同步
- get_graph：优先读 Neo4j，回退 PostgreSQL
- sync_project_graph：PostgreSQL entities/relationships → Neo4j 全量同步
- create/update/delete_node：直接操作 Neo4j + 同步 PostgreSQL Entity
- create/update/delete_edge：直接操作 Neo4j + 同步 PostgreSQL Relationship
- promote_node_to_agent：将图谱节点对应的 Entity 提升为 Agent（自动填充 action_space、goals 等）

## SimulationService 扩展方法
- get_project_dashboard：聚合项目统计（counts、graph_stats、latest_run、latest_round_summary、latest_report、scenario_template）
- get_agent_detail：Agent 详情 + entity_name + latest_state + memory_view + beliefs_view + trajectory（逐轮轨迹点）
- get_agent_memory：Agent 记忆视图（从 world_states 提取 agent_states 历史）
- get_agent_sessions：Agent 会话记录（逐轮 observation、belief_updates、candidate_actions、final_decision、reflection）
- get_agent_interactions：Agent 交互矩阵（interaction_matrix + influence_edges + agent_compare）

## Neo4j 图数据库操作（db/neo4j.py）
- attrs 字段使用 JSON 字符串序列化存储（_serialize_attrs / _deserialize_attrs），Neo4j 不支持 Map 类型属性
- neo4j_upsert_node / neo4j_delete_node / neo4j_upsert_edge / neo4j_delete_edge / neo4j_list_graph
- 节点标签：ProjectGraphNode，边标签：PROJECT_GRAPH_EDGE
- 按 project_id 隔离图数据

## 流式推演（SSE）
- POST /projects/{id}/simulations/stream
- 使用独立线程 + Queue 实现 SSE 事件流
- 事件类型：simulation_started → round_started → decision_results → round_completed → simulation_completed → simulation_result → end

## 两个 Demo 场景
- 案件推理（case_reasoning）：suspect / investigator / witness
  - 指标：suspicion_score, investigation_progress, witness_cooperation, tension_level
  - 动作：collect, verify, question, hide, deny, speak, clarify
- 舆情推演（social_opinion）：spreader / official / opinion_leader
  - 指标：public_sentiment, attention_level, tension_level
  - 动作：amplify, spread, respond, clarify

## 编码规范
- 后端代码在 apps/api/ 目录
- 前端代码在 apps/web/src/ 目录（多页面架构）
- SQL 脚本在 sql/ 目录
- 设计文档在 plan/ 目录
- API 文档在 api_doc/ 目录
- 中文注释，英文代码命名
- LLM 调用必须有 fallback 降级机制