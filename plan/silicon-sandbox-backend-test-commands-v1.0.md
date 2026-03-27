# Silicon Sandbox 后端测试命令手册 v1.1

这份文档用于本地手动验证后端能力，目标是：

- 可以从零启动环境
- 可以完整跑通项目主链路
- 可以验证抽取、图谱、Agent、Simulation、动态演化图谱、报告、报告问答
- 可以执行自动化测试与 smoke/demo 脚本

默认约定：

- 仓库根目录：`/Volumes/WorkFile/AIDriver`
- 后端目录：`/Volumes/WorkFile/AIDriver/apps/api`
- API 地址：`http://127.0.0.1:8000/api/v1`
- 当前 shell 以 `zsh` 为主
- 当前后端已支持数据库驱动的多供应商 LLM 控制面

---

## 1. 环境启动

### 1.1 启动数据库

```bash
cd /Volumes/WorkFile/AIDriver
docker compose up -d
```

### 1.2 查看容器状态

```bash
docker ps
```

应至少看到：

- `silicon-sandbox-postgres`
- `silicon-sandbox-neo4j`

### 1.3 启动后端

```bash
cd /Volumes/WorkFile/AIDriver/apps/api
conda activate ss
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

推荐优先使用**非 `--reload`** 启动，便于做稳定后端测试。

如果你确实需要自动重载，可改为：

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

---

## 2. 健康检查

### 2.1 检查 API 健康

```bash
curl -s http://127.0.0.1:8000/api/v1/health
```

预期返回中应包含：

- `postgres.connected`
- `neo4j.connected`

### 2.2 查看 OpenAPI

```bash
curl -s http://127.0.0.1:8000/openapi.json | jq '.info, .paths | keys | length'
```

---

## 3. LLM 控制面与路由策略

当前后端已支持：

- `llm_providers`
- `llm_models`
- `llm_routing_policies`

业务代码不再直接绑定某个固定 provider/model，而是通过：

- `task_type`
- `mode`
- `project_id`

由后端统一路由解析最终使用的模型。

### 3.1 查看 provider 列表

```bash
curl -s http://127.0.0.1:8000/api/v1/llm/providers | jq '.data'
```

### 3.2 查看 model 列表

```bash
curl -s http://127.0.0.1:8000/api/v1/llm/models | jq '.data'
```

### 3.3 查看 routing policy 列表

```bash
curl -s http://127.0.0.1:8000/api/v1/llm/routing-policies | jq '.data'
```

### 3.4 解析某个任务最终使用的模型

```bash
curl -s "http://127.0.0.1:8000/api/v1/llm/resolve?task_type=simulation_plan&mode=balanced" | jq '.data'
```

### 3.5 新增 provider

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/llm/providers \
  -H 'Content-Type: application/json' \
  -d '{"provider_key":"openai_compatible_test","display_name":"OpenAI Compatible Test","base_url":"https://example.com/v1","api_key_env":"TEST_API_KEY","provider_type":"openai_compatible","enabled":true}'
```

### 3.6 新增 model

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/llm/models \
  -H 'Content-Type: application/json' \
  -d '{"model_key":"fast_test_model","provider_key":"openai_compatible_test","display_name":"Fast Test Model","model_name":"test-fast","task_type":"simulation_plan","mode":"fast","enabled":true}'
```

### 3.7 新增 routing policy

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/llm/routing-policies \
  -H 'Content-Type: application/json' \
  -d '{"policy_key":"simulation_fast_default","task_type":"simulation_plan","mode":"fast","provider_key":"openai_compatible_test","model_key":"fast_test_model","priority":100,"enabled":true}'
```

---

## 4. 创建项目主链路

### 3.1 创建项目

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects \
  -H 'Content-Type: application/json' \
  -d '{"name":"Backend Test Run","scenario_type":"case_reasoning","description":"manual test","demo_dataset_code":"case_demo_001"}'
```

从返回结果中取出 `data.id`。

### 3.2 设置项目变量

在 `zsh` 中：

```bash
PROJECT_ID="这里替换成项目ID"
PROJECT_ID="65b64edf-09ed-4da3-9c22-1f4a4808b8aa"
```

在 `fish` 中：

```fish
set PROJECT_ID "0a884111-80c4-4ff8-b41b-8137aac20be0"
```

### 3.3 查看项目详情

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID
```

### 3.4 查看项目 dashboard

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/dashboard | jq '.data'
```

### 3.5 更新项目

```bash
curl -s -X PATCH http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID \
  -H 'Content-Type: application/json' \
  -d '{"name":"Backend Test Run Updated","description":"updated by manual test"}'
```

---

## 5. 文档相关测试

### 4.1 导入 demo 文档

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/documents/import-demo \
  -H 'Content-Type: application/json' \
  -d '{"demo_dataset_code":"case_demo_001"}'
```

### 4.2 文档列表

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/documents | jq '.data'
```

从返回中取出 `document_id`。

### 4.3 设置文档变量

```bash
DOCUMENT_ID="这里替换成document_id"
set DOCUMENT_ID "4c02124a-413d-475f-acea-673b6b2e8040"
```

### 4.4 文档详情

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/documents/$DOCUMENT_ID | jq '.data'
```

### 4.5 文档下载

```bash
curl -I http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/documents/$DOCUMENT_ID/download
```

### 4.6 文档预览

```bash
curl -I http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/documents/$DOCUMENT_ID/preview
```

### 4.7 上传自定义文档

示例上传一个本地文本文件：

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/documents \
  -F "file=@/Volumes/WorkFile/AIDriver/README.md"
```

---

## 6. 抽取与静态图谱

### 5.1 用规则抽取

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/extract \
  -H 'Content-Type: application/json' \
  -d '{"provider":"rule"}' | jq '.data'
```

### 5.2 用 LLM 抽取

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/extract \
  -H 'Content-Type: application/json' \
  -d '{"provider":"llm"}' | jq '.data'
```

也可以显式指定模式：

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/extract \
  -H 'Content-Type: application/json' \
  -d '{"provider":"llm","mode":"fast"}' | jq '.data'
```

重点关注：

- `provider`
- `source_method`
- `entity_count`
- `relationship_count`
- `timeline_event_count`

### 5.3 实体列表

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/entities | jq '.data'
```

### 5.4 时间线

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/timeline | jq '.data'
```

### 5.5 静态图谱

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph | jq '.data.metadata, .data.nodes[:3], .data.edges[:3]'
```

### 5.6 手动同步静态图谱到 Neo4j

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph/sync | jq '.data'
```

---

## 7. 图谱管理

### 6.1 新增图节点

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph/nodes \
  -H 'Content-Type: application/json' \
  -d '{"label":"测试节点","node_type":"person","attrs":{"source_type":"manual","note":"manual node"}}'
```

从返回中取出 `node.id`。

```bash
NODE_ID="这里替换成node_id"
```

### 6.2 修改图节点

```bash
curl -s -X PATCH http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph/nodes/$NODE_ID \
  -H 'Content-Type: application/json' \
  -d '{"label":"测试节点已更新","attrs":{"source_type":"manual","note":"updated"}}'
```

### 6.3 新增图边

你需要先准备两个节点 id。示例中假定有：

```bash
SOURCE_NODE_ID="这里替换"
TARGET_NODE_ID="这里替换"
```

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph/edges \
  -H 'Content-Type: application/json' \
  -d "{\"source\":\"$SOURCE_NODE_ID\",\"target\":\"$TARGET_NODE_ID\",\"edge_type\":\"related_to\",\"weight\":0.6,\"attrs\":{\"source_type\":\"manual\"}}"
```

从返回中取出 `edge.id`。

```bash
EDGE_ID="这里替换成edge_id"
```

### 6.4 修改图边

```bash
curl -s -X PATCH http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph/edges/$EDGE_ID \
  -H 'Content-Type: application/json' \
  -d '{"weight":0.8,"attrs":{"source_type":"manual","note":"updated"}}'
```

### 6.5 删除图边

```bash
curl -s -X DELETE http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph/edges/$EDGE_ID
```

### 6.6 删除图节点

```bash
curl -s -X DELETE http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph/nodes/$NODE_ID
```

---

## 8. Agent 相关测试

### 7.1 初始化 Agent

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/agents/init \
  -H 'Content-Type: application/json' \
  -d '{"provider":"rule"}' | jq '.data'
```

### 7.2 Agent 列表

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/agents | jq '.data'
```

从返回中取出一个 `agent.id`：

```bash
AGENT_ID="这里替换成agent_id"
```

### 7.3 单个 Agent 详情

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/agents/$AGENT_ID | jq '.data'
```

### 7.4 Agent memory

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/agents/$AGENT_ID/memory | jq '.data'
```

### 7.5 Agent sessions

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/agents/$AGENT_ID/sessions | jq '.data'
```

### 7.6 手动新增 Agent

你需要先准备一个现有 `entity_id`。

```bash
ENTITY_ID="这里替换成entity_id"
```

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/agents \
  -H 'Content-Type: application/json' \
  -d "{\"entity_id\":\"$ENTITY_ID\",\"role_type\":\"investigator\",\"goals_json\":[\"collect_evidence\"],\"beliefs_json\":[\"truth_is_hidden\"],\"traits_json\":[\"persistent\"],\"action_space_json\":[\"collect\",\"verify\"],\"persona_json\":{\"summary\":\"manual agent\"}}"
```

### 7.7 修改 Agent

```bash
curl -s -X PATCH http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/agents/$AGENT_ID \
  -H 'Content-Type: application/json' \
  -d '{"beliefs_json":["truth_is_hidden","timeline_has_gaps"],"persona_json":{"summary":"updated agent"}}'
```

### 7.8 删除 Agent

```bash
curl -s -X DELETE http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/agents/$AGENT_ID
```

### 7.9 图节点直接转 Agent

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/graph/nodes/$NODE_ID/promote-to-agent \
  -H 'Content-Type: application/json' \
  -d '{"role_type":"suspect"}'
```

---

## 9. Simulation 主链路

### 8.1 同步运行一次 simulation

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations \
  -H 'Content-Type: application/json' \
  -d '{"run_name":"manual_backend_run","max_rounds":2,"provider":"llm","mode":"balanced"}'
```

从返回中取出 `run_id`：

```bash
RUN_ID="这里替换成run_id"
set RUN_ID "fbc03948-acb0-42c3-9d0b-e869327176e2"
```

### 8.2 Simulation 详情

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID | jq '.data'
```

### 8.3 重点查看 LLM 来源字段

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID | jq '.data.run.summary_json'
```

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID | jq '.data.events[] | {event_code, decision_source: .payload_json.decision_source, plan_source_method: .payload_json.plan_source_method, reflection_source_method: .payload_json.reflection_source_method}'
```

再看 run 级来源汇总：

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID | jq '.data.run.summary_json.llm_usage'
```

### 8.4 所有轮次

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/rounds | jq '.data'
```

### 8.5 单轮详情

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/rounds/1 | jq '.data'
```

重点关注：

- `summary.narrative_summary`
- `summary.interaction_summary`
- `summary.information_gain`
- `state.snapshot_json.interaction_sessions`
- `state.snapshot_json.graph_snapshot`

### 8.6 多 Agent 联动聚合

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/agent-interactions | jq '.data'
```

---

## 10. 实时流式 simulation

```bash
curl -N -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/stream \
  -H 'Content-Type: application/json' \
  -d '{"run_name":"manual_stream_run","max_rounds":5,"provider":"llm","mode":"balanced"}'
```

预期会收到：

- `simulation_started`
- `round_started`
- `decision_results`
- `round_completed`
- `simulation_completed`
- `simulation_result`
- `end`

---

## 11. 互动 transcript 与社会交互验证

当前后端已支持每轮多方互动 session：

- `targeted_exchange`
- `group_discussion`
- `public_discussion`
- `public_statement`

### 11.1 查看某轮 interaction sessions

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/rounds/1 | jq '.data.state.snapshot_json.interaction_sessions'
```

### 11.2 只看 session 类型、参与者和对话 turns

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/rounds/1 | jq '.data.state.snapshot_json.interaction_sessions[] | {session_id, session_type, visibility, participant_roles, turns}'
```

### 11.3 查看 round summary 的 interaction 摘要

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/rounds/1 | jq '.data.summary.interaction_summary'
```

### 11.4 查看事件与 interaction session 的关联

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID | jq '.data.events[] | {event_code, interaction_session_refs: .payload_json.interaction_session_refs, utterance: .payload_json.utterance}'
```

---

## 12. 动态演化图谱

### 10.1 整个 run 的动态图谱

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/graph | jq '.data.metadata'
```

### 10.2 指定轮次动态图谱

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/graph/rounds/1 | jq '.data.metadata'
```

### 10.3 看节点和边的增量

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/graph | jq '.data.nodes[:5], .data.edges[:5]'
```

---

## 13. 干预与分支

### 11.1 创建干预

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/interventions \
  -H 'Content-Type: application/json' \
  -d '{"title":"manual intervention","description":"force a different path","intervention_type":"manual","payload_json":{"note":"manual test"}}'
```

从返回中取出 `intervention_id`：

```bash
INTERVENTION_ID="这里替换成intervention_id"
```

### 11.2 干预列表

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/interventions | jq '.data'
```

### 11.3 应用干预并 rerun

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/interventions/$INTERVENTION_ID/apply | jq '.data'
```

### 11.4 分支列表

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/branches | jq '.data'
```

---

## 14. 报告系统

### 12.1 生成报告

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports \
  -H 'Content-Type: application/json' \
  -d "{\"run_id\":\"$RUN_ID\",\"report_type\":\"summary\",\"mode\":\"balanced\"}"
```

从返回中取出 `report_id`：

```bash
REPORT_ID="这里替换成report_id"
set REPORT_ID "dec4c791-07fc-4f8a-a3ab-83e78e0c839c"
```

### 12.2 报告列表

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports | jq '.data'
```

### 12.3 报告详情

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports/$REPORT_ID | jq '.data'
```

重点关注：

- `report_json.report_source_method`
- `report_json.citation_index`
- `report_json.executive_summary`
- `report_json.round_overview`

### 12.4 下载 markdown 报告

```bash
curl -I http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports/$REPORT_ID/download
```

### 12.5 下载 JSON 报告

```bash
curl -I "http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports/$REPORT_ID/download?format=json"
```

### 12.6 报告问答

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports/$REPORT_ID/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"请总结这次演化的关键转折和最重要的角色。","mode":"balanced"}' | jq '.data'
```

---

## 15. 自动化测试命令

### 13.1 编译检查

```bash
cd /Volumes/WorkFile/AIDriver
python3 -m compileall apps/api/app apps/api/tests
```

### 13.2 全量单测

```bash
cd /Volumes/WorkFile/AIDriver/apps/api
conda run -n ss python -m unittest discover -s tests -p 'test_*.py'
```

当前预期：

- `Ran 31 tests ... OK`

### 13.3 单独跑 agent 初始化测试

```bash
cd /Volumes/WorkFile/AIDriver/apps/api
conda run -n ss python -m unittest tests.test_agent_initialization -v
```

### 13.4 单独跑 simulation 回归

```bash
cd /Volumes/WorkFile/AIDriver/apps/api
conda run -n ss python -m unittest tests.test_simulation_regression -v
```

---

## 16. Smoke / Demo 脚本

### 14.1 simulation smoke

```bash
cd /Volumes/WorkFile/AIDriver/apps/api
./scripts/smoke_simulation.sh
```

可选环境变量：

```bash
API_BASE_URL=http://127.0.0.1:8000/api/v1
PROJECT_ID=<existing_project_id>
PROJECT_NAME="Smoke Simulation Project"
SCENARIO_TYPE=case_reasoning
DEMO_DATASET_CODE=case_demo_001
RUN_NAME=smoke_simulation
MAX_ROUNDS=2
```

### 14.2 demo showcase

```bash
cd /Volumes/WorkFile/AIDriver/apps/api
./scripts/demo_showcase.sh
```

可选环境变量：

```bash
API_BASE_URL=http://127.0.0.1:8000/api/v1
PROJECT_ID=<existing_project_id>
PROJECT_NAME="Demo Showcase Project"
SCENARIO_TYPE=case_reasoning
DEMO_DATASET_CODE=case_demo_001
RUN_NAME=demo_showcase_run
MAX_ROUNDS=2
REPORT_TYPE=summary
REPORT_QUESTION="请总结这次演化的关键转折和最重要的角色。"
```

---

## 17. 最稳的一套完整验证顺序

推荐按这个顺序执行：

1. `docker compose up -d`
2. 启动后端
3. `curl /health`
4. 创建项目
5. 导入 demo 文档
6. `extract`
7. `agents/init`
8. 创建 simulation
9. 看 simulation detail / rounds / interaction_sessions / graph
10. 创建 report
11. 调用 report chat

---

## 18. 常见问题

### 16.1 zsh 中不要直接写 `<PROJECT_ID>`

错误示例：

```bash
curl http://127.0.0.1:8000/api/v1/projects/<PROJECT_ID>/extract
```

这会被 shell 当成重定向。

正确做法：

```bash
PROJECT_ID="真实项目ID"
curl http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/extract
```

### 16.2 fish 中变量写法不同

```fish
set PROJECT_ID "真实项目ID"
```

### 16.3 如果 8000 端口被占用

```bash
lsof -ti :8000 | xargs kill
```

### 16.4 如果 Neo4j 启动失败

先看状态：

```bash
docker ps
```

再看日志：

```bash
docker compose logs neo4j --tail=100
```

### 18.5 如何确认本次是否真实命中 LLM

优先查看这些字段：

- extract:
  - `source_method`
- simulation:
  - `run.summary_json.llm_usage`
  - `events[].payload_json.plan_source_method`
  - `events[].payload_json.reflection_source_method`
  - `round_summaries[].graph_judge_source_method`
- report:
  - `report_json.report_source_method`

常见取值：

- `real_llm`
- `template_fallback`
- `llm_disabled`
- `real_llm_graph_judge`
- `rule_graph_judge`
- `skipped_graph_judge`

---

## 19. 备注

当前系统中：

- CRUD / 查询接口返回真实数据库或 Neo4j 数据
- 生成型链路默认优先真实 LLM：
  - extract
  - simulation
  - report
  - report chat
- 当前 simulation 已支持多方互动 transcript
- 可以通过返回字段里的 `source_method` / `decision_source` / `plan_source_method` / `reflection_source_method` 判断本次是否真实命中 LLM
