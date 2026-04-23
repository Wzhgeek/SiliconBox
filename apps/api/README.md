# Silicon Sandbox API

![Silicon Sandbox 品牌标识](../../silicon-sandbox-ui/src/assets/logo/SS_logo_text.png)

**Silicon Sandbox** 的主后端（FastAPI），与 [仓库总说明](../../README.md)、推荐前端 [Silicon Sandbox UI](../../silicon-sandbox-ui/) 配套；默认在 **http://127.0.0.1:8000** 提供 `/api/v1` REST 服务。

---

## 本地启动

1. 在仓库根目录复制环境变量文件：

```bash
cp .env.example .env
```

2. 启动 PostgreSQL 和 Neo4j：

```bash
docker compose up -d
```

3. 激活 Python 环境并安装依赖：

```bash
conda activate ss
pip install -r apps/api/requirements.txt
```

如需启用 `pdf/docx -> markdown` 本地解析链路（Docling + Unstructured 回退），建议同时安装系统依赖：

```bash
# macOS 示例
brew install poppler tesseract libreoffice
```

说明：

- PDF 上传默认先走 `PyMuPDF` 快速文本提取（通常明显更快）。
- 对扫描版或复杂版式 PDF，会自动回退到 Docling / Unstructured，首次可能下载并加载模型，耗时较长属正常。
- 如日志出现 HuggingFace 未认证提示，可配置 `HF_TOKEN` 以获得更高下载速率与更稳定拉取。

4. 启动 API：

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

建议在 `apps/api` 目录执行第 4 步。

## 产品级多供应商 LLM 架构

后端现在支持四层 LLM 架构：

1. `.env`
   - 作为默认配置来源和启动时 bootstrap 输入
2. `llm_providers`
   - 统一供应商注册
3. `llm_models`
   - 统一模型目录
4. `llm_routing_policies`
   - 统一任务路由策略，支持 `task_type + mode + project override`

运行时原则：

- 业务代码只传：
  - `task_type`
  - `mode`
  - `project_id`
- 实际使用哪个 provider/model，由路由层统一解析
- 如果数据库里没有匹配策略，才回退到 `.env`

当前已提供的控制面 API：

```bash
GET    /api/v1/llm/providers
POST   /api/v1/llm/providers
PATCH  /api/v1/llm/providers/{provider_id}
DELETE /api/v1/llm/providers/{provider_id}

GET    /api/v1/llm/models
POST   /api/v1/llm/models
PATCH  /api/v1/llm/models/{model_id}
DELETE /api/v1/llm/models/{model_id}

GET    /api/v1/llm/routing-policies
POST   /api/v1/llm/routing-policies
PATCH  /api/v1/llm/routing-policies/{policy_id}
DELETE /api/v1/llm/routing-policies/{policy_id}

GET    /api/v1/llm/resolve?task_type=simulation_decision&mode=fast&project_id=<project_id>
```

推荐的 mode：

- `fast`
- `balanced`
- `deep`

典型任务类型包括：

- `extract`
- `simulation_plan`
- `simulation_decision`
- `simulation_reflection`
- `graph_judge`
- `report_builder`
- `report_chat`
- `dialogue`

## 场景控制面

后端现在支持产品级场景控制面，场景配置不再只能依赖内置 Python adapter。

控制面资源包括：

1. `scenario_definitions`
2. `scenario_role_templates`
3. `scenario_rule_configs`
4. `scenario_interaction_templates`
5. `scenario_graph_policies`
6. `scenario_report_templates`

默认会 bootstrap 两个完整示例场景：

- `case_reasoning`
- `social_opinion`

启动时会自动补齐默认场景的子资源模板，并刷新运行时缓存。

场景 API：

```bash
GET    /api/v1/scenarios
POST   /api/v1/scenarios
GET    /api/v1/scenarios/{scenario_id}
PATCH  /api/v1/scenarios/{scenario_id}
DELETE /api/v1/scenarios/{scenario_id}
GET    /api/v1/scenarios/{scenario_id}/validate
POST   /api/v1/scenarios/{scenario_id}/publish

GET    /api/v1/scenarios/{scenario_id}/roles
POST   /api/v1/scenarios/{scenario_id}/roles
PATCH  /api/v1/scenarios/{scenario_id}/roles/{role_template_id}
DELETE /api/v1/scenarios/{scenario_id}/roles/{role_template_id}

GET    /api/v1/scenarios/{scenario_id}/rules
POST   /api/v1/scenarios/{scenario_id}/rules
PATCH  /api/v1/scenarios/{scenario_id}/rules/{rule_config_id}
DELETE /api/v1/scenarios/{scenario_id}/rules/{rule_config_id}

GET    /api/v1/scenarios/{scenario_id}/interactions
POST   /api/v1/scenarios/{scenario_id}/interactions
PATCH  /api/v1/scenarios/{scenario_id}/interactions/{template_id}
DELETE /api/v1/scenarios/{scenario_id}/interactions/{template_id}

GET    /api/v1/scenarios/{scenario_id}/graph-policies
POST   /api/v1/scenarios/{scenario_id}/graph-policies
PATCH  /api/v1/scenarios/{scenario_id}/graph-policies/{policy_id}
DELETE /api/v1/scenarios/{scenario_id}/graph-policies/{policy_id}

GET    /api/v1/scenarios/{scenario_id}/report-templates
POST   /api/v1/scenarios/{scenario_id}/report-templates
PATCH  /api/v1/scenarios/{scenario_id}/report-templates/{template_id}
DELETE /api/v1/scenarios/{scenario_id}/report-templates/{template_id}
```

最小 curl 示例：

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/scenarios \
  -H 'Content-Type: application/json' \
  -d '{
    "scenario_type":"organization_conflict",
    "display_name":"组织冲突",
    "description":"组织内部多方博弈",
    "enabled":true,
    "config_json":{"default_person_role":"participant"}
  }'
```

```bash
curl -s http://127.0.0.1:8000/api/v1/scenarios/<SCENARIO_ID>/validate
curl -s -X POST http://127.0.0.1:8000/api/v1/scenarios/<SCENARIO_ID>/publish
```

配置校验失败时会返回结构化错误：

```json
{
  "detail": {
    "code": "invalid_scenario_config",
    "message": "scenario config validation failed",
    "scenario_id": "...",
    "scenario_type": "organization_conflict",
    "field_errors": [
      {"field": "interactions", "message": "default interaction template is required"}
    ]
  }
}
```

运行时规则：

- 新 run 会绑定创建时的场景版本
- 已运行的 run 不受后续场景编辑影响
- 运行时缓存只加载通过校验且启用的场景

## 文件存储约定

上传或导入的项目材料会保存在项目级目录：

```bash
data/uploads/<project_code>/documents/
```

这样做的目的是：

- 项目隔离明确
- 便于后续增加原始文件下载与预览
- 删除项目时可以同步清理项目文件目录

## 健康检查

```bash
curl http://127.0.0.1:8000/api/v1/health
```

成功时会返回 PostgreSQL 和 Neo4j 的连通状态。

## Simulation Smoke Check

启动 API 后，可以用下面的脚本快速验证 simulation 主链路、`llm_deepseek` 命中情况，以及事件里是否带上了 LLM 决策信息：

```bash
cd apps/api
chmod +x scripts/smoke_simulation.sh
./scripts/smoke_simulation.sh
```

可选环境变量：

```bash
API_BASE_URL=http://127.0.0.1:8000/api/v1
PROJECT_ID=<existing_project_id>
PROJECT_NAME=Smoke Simulation Project
SCENARIO_TYPE=case_reasoning
DEMO_DATASET_CODE=case_demo_001
RUN_NAME=smoke_simulation
MAX_ROUNDS=2
```

脚本会输出：

- health 状态
- 自动创建项目（或复用已有项目）
- demo 导入、extract、agents/init 结果
- 新建的 `run_id`
- `summary_json`
- 每个事件的 `decision_source / llm_error / summary / rationale`
- `llm_deepseek_count / fallback_rule_count`

## Simulation Round APIs

后端现在支持按轮次读取 simulation 数据，适合前端做逐轮回放或分步展示：

```bash
curl http://127.0.0.1:8000/api/v1/projects/<project_id>/simulations/<run_id>/rounds
curl http://127.0.0.1:8000/api/v1/projects/<project_id>/simulations/<run_id>/rounds/1
```

返回内容包括：

- `run` 元数据
- 指定轮次的 `state`
- 该轮的 `events`

其中 `events[].payload_json` 会包含：

- `decision_source`
- `decision_summary`
- `decision_rationale`
- `priority_score`
- `risk_score`
- `llm_raw_plan`
- `llm_raw_reflection`

## Project Management APIs

项目管理目前支持：

```bash
POST   /api/v1/projects
GET    /api/v1/projects
GET    /api/v1/projects/{project_id}
PATCH  /api/v1/projects/{project_id}
DELETE /api/v1/projects/{project_id}
GET    /api/v1/projects/{project_id}/dashboard
```

`PATCH` 可用于项目重命名、描述更新、状态更新。

`dashboard` 会返回：

- 项目基础信息
- 文档/实体/关系/Agent/Simulation/Branch/Intervention 计数
- 图谱统计
- 最新 simulation 摘要
- 当前场景模板信息

## Document File APIs

文档管理目前支持：

```bash
GET /api/v1/projects/{project_id}/documents
GET /api/v1/projects/{project_id}/documents/{document_id}
GET /api/v1/projects/{project_id}/documents/{document_id}/download
GET /api/v1/projects/{project_id}/documents/{document_id}/preview
```

其中：

- `download` 返回原始文件附件
- `preview` 对 `txt/md/json` 返回文本预览，对 `pdf` 返回浏览器可内联预览的文件响应

## Simulation SSE Stream

后端也支持通过 SSE 实时接收模拟推进过程，适合前端做动态演化展示：

```bash
curl -N -X POST http://127.0.0.1:8000/api/v1/projects/<project_id>/simulations/stream \
  -H 'Content-Type: application/json' \
  -d '{"run_name":"stream-demo","max_rounds":2,"provider":"rule"}'
```

SSE 事件顺序通常为：

- `simulation_started`
- `round_started`
- `decision_results`
- `round_completed`
- `simulation_completed`
- `simulation_result`
- `end`

其中：

- `round_started` 会带当前轮开始时的 world state
- `decision_results` 会带每个 agent 的候选动作、summary、rationale、priority/risk
- `round_completed` 会带 accepted actions、事件列表、下一轮 state、branches

## Dynamic Simulation Graph APIs

后端现在支持把“静态抽取图谱 + 模拟轮次增量”合并成动态图谱，适合前端展示图谱随推演逐轮扩展：

```bash
curl http://127.0.0.1:8000/api/v1/projects/<project_id>/simulations/<run_id>/graph
curl http://127.0.0.1:8000/api/v1/projects/<project_id>/simulations/<run_id>/graph/rounds/1
```

返回内容包括：

- `nodes`
  - 抽取得到的实体节点
  - 模拟过程中生成的 `simulation_event` 事件节点
- `edges`
  - 抽取得到的基础关系边
  - 基于 `relationship_deltas` 累积出的动态图谱边
  - 事件节点到相关实体的 `involves` 边
- `metadata`
  - `graph_mode`
  - `run_id`
  - `round_no`
  - `requested_round_no`
- `event_node_count`
- `dynamic_edge_count`

## Run 场景版本绑定

每次 simulation run 会记录：

- `scenario_id`
- `scenario_type`
- `scenario_version_no`
- `scenario_snapshot_summary`
- `base_graph_summary`

这些字段会出现在：

- `GET /api/v1/projects/{project_id}/simulations/{run_id}`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}/rounds`
- `GET /api/v1/projects/{project_id}/dashboard`
- 报告 JSON 的 `scenario` 区块

这样可以保证：

- 新 run 永远绑定创建当时的场景版本
- 报告和回放都能解释“本次 simulation 是基于哪版场景定义”

## 报告交付与导出

报告现在是完整交付视图，而不只是 run 明细的附属品。固定顶层 schema 包括：

- `project`
- `run`
- `scenario`
- `executive_summary`
- `round_overview`
- `key_turning_points`
- `agent_analysis`
- `graph_evolution_analysis`
- `interaction_analysis`
- `intervention_branch_analysis`
- `risks_uncertainties`
- `evidence_index`
- `citation_index`
- `report_source_method`
- `generation_metrics`

报告接口：

```bash
POST /api/v1/projects/{project_id}/reports
GET  /api/v1/projects/{project_id}/reports
GET  /api/v1/projects/{project_id}/reports/{report_id}
GET  /api/v1/projects/{project_id}/reports/{report_id}/download
POST /api/v1/projects/{project_id}/reports/{report_id}/chat
```

报告创建的 `mode` 建议：

- `fast`
  - 默认模式
  - 使用更轻的 LLM 路由和更小的 prompt
  - 由 LLM 生成执行摘要，其他结构化部分由系统稳定拼装
- `balanced`
  - 兼顾速度和表达质量
- `deep`
  - 预留给更重的模型和更长上下文

下载格式：

- `format=md`
- `format=json`
- `format=pdf`

示例：

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/<PROJECT_ID>/reports/<REPORT_ID>/download
curl -s http://127.0.0.1:8000/api/v1/projects/<PROJECT_ID>/reports/<REPORT_ID>/download?format=json
curl -o report.pdf http://127.0.0.1:8000/api/v1/projects/<PROJECT_ID>/reports/<REPORT_ID>/download?format=pdf
```

设计目标是：

- 用户可以只阅读 report，不必查看底层 run detail
- `interaction_analysis` 会直接纳入 transcript / interaction outcome 摘要
- `citation_index` 会给出 round / event / graph explanation 线索

## 观测与 Tracing

后端现在把 LLM 调用和 simulation 阶段指标持久化到数据库。

观测 API：

```bash
GET /api/v1/observability/llm-calls
GET /api/v1/observability/llm-calls/{trace_id}
GET /api/v1/observability/simulations/{run_id}/metrics
GET /api/v1/observability/scenario-errors
```

`llm_call_traces` 记录：

- `task_type`
- `mode`
- `provider_code`
- `model_code`
- `source_method`
- `latency_ms`
- `prompt_tokens`
- `completion_tokens`
- `total_tokens`
- `cache_hit`
- `fallback_used`
- `status`
- `error_code/error_message`

说明：

- 真实命中模型时，`source_method` 通常是 `real_llm`
- 命中缓存时，`source_method` 会是 `cache_hit`
- 超时或结构化失败回退时，会记录 `template_fallback`
- `report_builder` 当前采用“极简 LLM 执行摘要 + 固定 schema 拼装”的策略，以降低真实调用超时风险

`simulation_run_metrics` 记录：

- `decision_phase_ms`
- `rule_phase_ms`
- `interaction_phase_ms`
- `event_phase_ms`
- `graph_judge_phase_ms`
- `state_update_phase_ms`
- `report_build_ms`
- `graph_update_source_counts`
- `fallback_counts`

场景配置校验失败也会写入 `scenario_config_errors`，可通过观测接口查询。

节点中的 `attrs.dynamic_state` / `attrs.agent_state` 会带当前轮次下的状态信息，例如：

- `exposure_score`
- `last_round_visible`
- `pressure_level`
- `knowledge_score`
- `selected_action`

## Neo4j Graph Management APIs

静态项目图谱现在以 Neo4j 为主存储与管理接口：

```bash
GET    /api/v1/projects/{project_id}/graph
POST   /api/v1/projects/{project_id}/graph/sync
POST   /api/v1/projects/{project_id}/graph/nodes
PATCH  /api/v1/projects/{project_id}/graph/nodes/{node_id}
DELETE /api/v1/projects/{project_id}/graph/nodes/{node_id}
POST   /api/v1/projects/{project_id}/graph/edges
PATCH  /api/v1/projects/{project_id}/graph/edges/{edge_id}
DELETE /api/v1/projects/{project_id}/graph/edges/{edge_id}
```

说明：

- `graph/sync` 会把 PostgreSQL 中抽取出的实体与关系同步到 Neo4j
- `GET /graph` 会优先读取 Neo4j 图谱
- 手动图谱编辑接口当前直接操作 Neo4j

## Agent CRUD APIs

角色管理目前支持：

```bash
POST   /api/v1/projects/{project_id}/agents/init
GET    /api/v1/projects/{project_id}/agents
GET    /api/v1/projects/{project_id}/agents/{agent_id}
GET    /api/v1/projects/{project_id}/agents/{agent_id}/memory
GET    /api/v1/projects/{project_id}/agents/{agent_id}/sessions
POST   /api/v1/projects/{project_id}/agents
PATCH  /api/v1/projects/{project_id}/agents/{agent_id}
DELETE /api/v1/projects/{project_id}/agents/{agent_id}
```

其中单个 Agent 详情会额外返回：

- `entity_name`
- `latest_state`
- `memory_view`
- `beliefs_view`
- `trajectory`

可用于做单 Agent 决策轨迹、memory/belief 可视化。

新增的 Agent 专用接口含义如下：

- `memory`
  - 当前 Agent 的结构化记忆视图
  - 当前 beliefs / goals / knowledge scope
  - 最新状态
- `sessions`
  - 每轮 LangGraph 认知过程的持久化结果
  - `observation_summary`
  - `belief_updates`
  - `candidate_actions`
  - `final_decision`
  - `reflection_notes`
  - `llm_raw_plan`
  - `llm_raw_reflection`

## Agent Cognition Persistence

每轮 simulation 结束后，Agent 的认知过程会持久化到：

```bash
world_states.snapshot_json.agent_cognition_logs
```

每个 log 至少包含：

- `agent_id`
- `observation_summary`
- `belief_updates`
- `candidate_actions`
- `final_decision`
- `reflection_notes`
- `llm_raw_plan`
- `llm_raw_reflection`
- `session_key`

这使得后端不仅能返回最终动作，还能回放每轮 observe / plan / reflect 的原始结果。

## Round Summaries

simulation 详情和 round 接口现在会直接返回每轮总结，便于做演示和回放：

- `GET /api/v1/projects/{project_id}/simulations/{run_id}`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}/rounds`
- `GET /api/v1/projects/{project_id}/simulations/{run_id}/rounds/{round_no}`

新增字段：

- `round_summaries`
- `summary`

每轮总结包括：

- 本轮动作数、事件数
- 新增图谱节点/边数量
- GraphJudge notes
- 关键 metrics
- 每个 agent 的摘要与优先动作
- `narrative_summary`

## Dynamic Graph Explanation

动态图谱 metadata 现在提供更稳定的解释字段：

- `snapshot_node_count`
- `snapshot_edge_count`
- `judge_node_count`
- `judge_edge_count`
- `graph_explanation`

`graph_explanation` 会描述：

- 当前图谱真源
- 是否包含 judge 更新
- 是否包含事件节点
- 节点/边类型分布

## Report APIs

后端现在支持最小报告闭环：

```bash
POST /api/v1/projects/{project_id}/reports
GET  /api/v1/projects/{project_id}/reports
GET  /api/v1/projects/{project_id}/reports/{report_id}
GET  /api/v1/projects/{project_id}/reports/{report_id}/download
POST /api/v1/projects/{project_id}/reports/{report_id}/chat
```

用途：

- `reports.create`
  - 基于 simulation run 生成结构化报告和 markdown
- `reports.list/detail`
  - 读取报告底稿
- `reports.chat`
  - 基于报告和演化摘要答复用户问题

当前报告至少包含：

- `executive_summary`
- `round_overview`
- `key_turning_points`
- `agent_analysis`
- `graph_evolution_analysis`
- `intervention_branch_analysis`
- `risks_uncertainties`
- `evidence_index`

`report chat` 的回答会优先基于：

- 报告 JSON
- 报告 markdown
- round summaries
- turning points / citations

`download` 当前支持：

- 默认 `md`
- `?format=json`

## Demo Showcase Script

如果你要从“项目创建 -> demo 导入 -> extract -> agents/init -> simulation -> dynamic graph -> report -> report chat”一键走通，可以直接运行：

```bash
cd apps/api
chmod +x scripts/demo_showcase.sh
./scripts/demo_showcase.sh
```

可选环境变量：

```bash
API_BASE_URL=http://127.0.0.1:8000/api/v1
PROJECT_ID=<existing_project_id>
PROJECT_NAME=Demo Showcase Project
SCENARIO_TYPE=case_reasoning
DEMO_DATASET_CODE=case_demo_001
RUN_NAME=demo_showcase_run
MAX_ROUNDS=2
REPORT_TYPE=summary
REPORT_QUESTION=请总结这次演化的关键转折和最重要的角色。
```

---

## 相关文档

- [**仓库总 README**](../../README.md)：整体能力、本地启动四步、仓库结构。  
- [**前端 `silicon-sandbox-ui` README**](../../silicon-sandbox-ui/README.md)：Vite 联调、环境变量、部署提示。  
- [**OpenAPI 定义**](../../api_doc/openapi.json)（`api_doc/openapi.json`）。
