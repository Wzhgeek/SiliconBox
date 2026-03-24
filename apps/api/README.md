# Silicon Sandbox API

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

4. 启动 API：

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

建议在 `apps/api` 目录执行第 4 步。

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
