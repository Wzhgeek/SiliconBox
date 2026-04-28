# Silicon Sandbox 工程升级路线图（v2）

## 已完成

- 启动生命周期改为 `lifespan`，去掉过时的 `@app.on_event("startup")`
- `simulation_run` 状态与时间戳修正为真实运行态，失败会落库
- LLM provider metadata 在配置解析失败时不再静默误标为 fallback
- 前后端 `report_json` / `markdown_content` 契约对齐，并保留兼容层
- 前端 `eslint` 清零，`build` 可通过
- 补齐基础 CI：后端 `pytest`、前端 `lint/build`
- 启动时自动建表 / schema patch 增加环境开关，默认仅 `local` 启用

## 下一阶段

### 1. 数据库迁移正式化

- 引入 `Alembic`
- 将 `app/main.py` 中的 `_apply_schema_patches()` 拆成可追踪迁移脚本
- 约束：生产环境禁止应用进程直接执行 DDL

### 2. 长任务编排化

- 为 `extract` / `simulation` / `report` 建立统一 `job orchestration`
- 执行层与 API 解耦：API 只创建任务，SSE 只消费任务进度
- 最低要求：
  - retry
  - cancel
  - resume
  - timeout
  - structured progress

### 3. Simulation Core 纯领域化

- `decision / reflection / graph_judge` 与 DB/LLM 配置解析彻底解耦
- 通过 adapter / dependency injection 注入：
  - LLM invoke
  - persistence
  - telemetry
- 目标：核心引擎可离线单测，无数据库副作用

### 4. 存储边界收敛

- `Postgres` 作为事实源
- `Neo4j` 作为 projection / query view
- 禁止请求内双写；改为 projector 或 replay 同步

### 5. 前端结构拆分

- 拆 `ProjectDetailPage`
  - documents
  - graph
  - agents
  - simulations
  - reports
- 抽离 data hooks 和 JSON normalization helpers

## 产品方向建议

- 主线产品：案件推理 / 舆情分析工作台
- 模板演示：世界杯、三国、审稿
- 平台化能力延后到第二阶段：
  - 场景模板版本管理
  - 场景评估
  - Prompt / policy 实验回放
