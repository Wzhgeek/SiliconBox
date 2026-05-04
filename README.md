# Silicon Sandbox

<p align="center"><img src="apps/web/public/favicon.svg" alt="Silicon Sandbox" width="96" /></p>

Silicon Sandbox 是一套面向案件推理与舆情推演的分析工作台。它把材料整理、图谱抽取、角色生成、仿真推演和报告交付串成一条完整流程，让团队可以从原始材料快速进入结构化分析与情境推演。

默认工作台是 [`apps/web`](apps/web/)（Vite 7 + React 19 + Tailwind CSS 3.4），后端服务位于 [`apps/api`](apps/api/)。

## 它能做什么

- 材料管理：创建项目，上传或导入材料，统一管理分析输入。
- 图谱抽取：将文本转成实体、关系和时间线，并支持流式预览。
- 角色生成：基于抽取结果初始化 Agent，用于后续多轮推演。
- 模拟推演：围绕场景设定运行多轮仿真，观察关系变化与关键事件。
- 报告交付：支持简版与详版两类报告，并提供报告问答与导出能力。

## 两类报告

- 简版报告：单次 LLM 生成，段落更少，适合快速交付、汇报或演示。
- 详版报告：按 section 分段生成，并限制每段篇幅，适合正式分析、存档和复盘。

## 适合的使用方式

1. 创建项目并导入材料。
2. 发起图谱与时间线抽取。
3. 初始化角色并补充关键设定。
4. 运行模拟，查看历史与演化过程。
5. 生成报告，并通过问答继续追问结论依据。

## 仓库结构

- [`apps/api`](apps/api/)：主 API 与核心业务服务。
- [`apps/web`](apps/web/)：前端工作台（Vite 7 + React 19 + React Router 7 + React Query 5 + Tailwind CSS 3.4 + Cytoscape 3）。
- [`sql`](sql/)：数据库初始化脚本。
- [`api_doc/openapi.json`](api_doc/openapi.json)：接口定义导出。
- [`plan`](plan/)：规划与补充设计文档。

## 本地启动

### 1. 准备配置

```bash
cp .env.example .env
```

至少需要补齐数据库连接与 LLM 相关配置。

### 2. 启动数据库

```bash
docker compose up -d
```

默认会启动 PostgreSQL 与 Neo4j。

### 3. 内置场景模板（案件 / 舆情 / 世界杯叙事 / 审稿 / 三国）

后端在 **首次启动** 时会自动建表并执行 `ScenarioRegistryService.bootstrap_defaults()`，把上述场景写入 `scenario_definitions` 及子资源（与「社会舆情基础模板」同一套机制）。也可在配置好 `.env` 后单独预置：

```bash
cd apps/api
pip install -r requirements.txt
python scripts/bootstrap_scenarios.py
```

使用仓库根目录 [`start-dev.sh`](start-dev.sh) 时，在 Docker 就绪后会自动重试执行该脚本（可用 `SKIP_SCENARIO_BOOTSTRAP=1` 跳过）。

### 4. 启动后端

```bash
cd apps/api
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

服务默认运行在 `http://127.0.0.1:8000`。

### 5. 启动前端

```bash
cd apps/web
npm install
npm run dev
```

工作台默认运行在 `http://localhost:3001`（Windows 上避开 Docker Desktop 占用的 :3000），开发环境会自动代理 `/api/v1` 到本地后端 `:8000`。

> 亦可直接运行仓库根目录的 [`start-dev.sh`](start-dev.sh) 一键启动后端 + 前端。

## 产品特性

- 多供应商 LLM 路由：可以按图谱、角色、仿真、报告等任务分配模型。
- 场景控制面：支持管理角色模板、规则、交互模板与报告模板。
- 报告问答：用户可以围绕已生成报告继续追问，而不必重新翻查全部原始过程。
- 观测能力：记录 LLM 调用、场景错误和模拟指标，便于定位问题与复盘。

## 相关文档

- [**前端工作台 `apps/web`**](apps/web/README.md)：技术栈、本地联调、页面与脚本文档。  
- [**后端 `apps/api`**](apps/api/README.md)：环境、多供应商 LLM、接口与运维说明。  
- [**OpenAPI 导出**](api_doc/openapi.json)：接口机器可读定义（可导入 Postman 等）。
