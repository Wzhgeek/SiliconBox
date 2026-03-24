---
inclusion: auto
---

# Silicon Sandbox 项目上下文

## 产品定位
Silicon Sandbox 是一个智能沙盘模拟平台，用于复杂事件分析和未来演化推演。
第一阶段聚焦两个 Demo 场景：案件推理沙盘、社会舆情推演沙盘。

## 技术栈

### 后端（已实现）
- API：FastAPI (Python, conda env: ss)
- ORM：SQLAlchemy 2.0 + Pydantic Settings
- 数据库：PostgreSQL 15 + Neo4j（Docker 部署）
- 抽取：RuleExtractor（已实现）、LLMExtractor（待实现）
- 端口：API 8000, PostgreSQL 5432, Neo4j 7687/7474

### 前端（开发中）
- 框架：Next.js + Vue3 + Nuxt
- 图谱可视化：Cytoscape.js
- 时间线：vis-timeline
- 3D 场景：Three.js
- 样式：Tailwind CSS

### 多智能体与推理（规划中）
- 多智能体框架：Mesa / LangGraph
- 图谱增强：GraphRAG, Neo4j, Memgraph
- 因果推理：pgmpy, DoWhy
- 文本抽取：LlamaIndex, Unstructured
- 监控评估：Langfuse

## 数据库（13 张核心表）
projects, documents, jobs, entities, relationships, agents,
simulation_runs, world_states, timeline_events, hypothesis_branches,
interventions, reports, scenario_templates

## API 路由（/api/v1）
- 项目管理：POST/GET /projects, GET /projects/{id}
- 文档管理：POST/GET /projects/{id}/documents, POST import-demo
- 抽取：POST /projects/{id}/extract
- 图谱：GET /projects/{id}/graph, /entities, /timeline
- Agent：POST /projects/{id}/agents/init, GET /agents
- 模拟：POST /projects/{id}/simulations, GET /simulations/{run_id}
- 干预分支：POST /interventions, POST /interventions/{id}/apply, GET /branches
- 任务：GET /jobs/{id}
- 健康：GET /health

## 核心业务流程
1. 创建项目 → 选择场景类型
2. 导入材料 → 上传或一键导入 Demo 数据
3. 自动抽取 → 实体、关系、事件写入 PostgreSQL
4. 展示图谱 → Cytoscape 可视化
5. 初始化 Agent → 从实体生成角色
6. 运行模拟 → 多轮离散事件驱动
7. 干预实验 → 注入变量重新推演
8. 输出报告 → 因果链、干预建议

## 两个 Demo 场景
- 案件推理：suspect / investigator / witness
- 舆情推演：spreader / official / opinion_leader

## 编码规范
- 后端代码在 apps/api/ 目录
- 前端代码在 apps/web/ 目录
- SQL 脚本在 sql/ 目录
- 设计文档在 plan/ 目录
- 中文注释，英文代码命名
