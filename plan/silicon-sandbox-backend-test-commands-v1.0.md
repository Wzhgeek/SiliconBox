# Silicon Sandbox 后端测试命令手册 v1.0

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
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

如果你不想用自动重载，可改为：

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

## 3. 创建项目主链路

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
set PROJECT_ID "这里替换成项目ID"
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

## 4. 文档相关测试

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
set DOCUMENT_ID "ccfea721-a80c-4aed-8761-04116f9d7754"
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

## 5. 抽取与静态图谱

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

## 6. 图谱管理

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

## 7. Agent 相关测试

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

## 8. Simulation 主链路

### 8.1 同步运行一次 simulation

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations \
  -H 'Content-Type: application/json' \
  -d '{"run_name":"manual_backend_run","max_rounds":2,"provider":"llm"}'
```

从返回中取出 `run_id`：

```bash
RUN_ID="这里替换成run_id"
set RUN_ID "cbb6ae8c-03cd-4cc4-a847-fe74f4a1cd2e"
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

### 8.4 所有轮次

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/rounds | jq '.data'
```

### 8.5 单轮详情

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/rounds/1 | jq '.data'
```

### 8.6 多 Agent 联动聚合

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/$RUN_ID/agent-interactions | jq '.data'
```

---

## 9. 实时流式 simulation

```bash
curl -N -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/simulations/stream \
  -H 'Content-Type: application/json' \
  -d '{"run_name":"manual_stream_run","max_rounds":5,"provider":"llm"}'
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

## 10. 动态演化图谱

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

## 11. 干预与分支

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

## 12. 报告系统

### 12.1 生成报告

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports \
  -H 'Content-Type: application/json' \
  -d "{\"run_id\":\"$RUN_ID\",\"report_type\":\"summary\"}"
```

从返回中取出 `report_id`：

```bash
REPORT_ID="这里替换成report_id"
set REPORT_ID "c73e1b18-8941-4f8a-9a51-756cce2ee680"
```

### 12.2 报告列表

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports | jq '.data'
```

### 12.3 报告详情

```bash
curl -s http://127.0.0.1:8000/api/v1/projects/$PROJECT_ID/reports/$REPORT_ID | jq '.data'
```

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
  -d '{"message":"请总结这次演化的关键转折和最重要的角色。"}' | jq '.data'
```

---

## 13. 自动化测试命令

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

## 14. Smoke / Demo 脚本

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

## 15. 最稳的一套完整验证顺序

推荐按这个顺序执行：

1. `docker compose up -d`
2. 启动后端
3. `curl /health`
4. 创建项目
5. 导入 demo 文档
6. `extract`
7. `agents/init`
8. 创建 simulation
9. 看 simulation detail / rounds / graph
10. 创建 report
11. 调用 report chat

---

## 16. 常见问题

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

---

## 17. 备注

当前系统中：

- CRUD / 查询接口返回真实数据库或 Neo4j 数据
- 生成型链路默认优先真实 LLM：
  - extract
  - simulation
  - report
  - report chat
- 可以通过返回字段里的 `source_method` / `decision_source` / `plan_source_method` / `reflection_source_method` 判断本次是否真实命中 LLM
