# Silicon Sandbox 数据库表结构设计 v1.0

基于以下文档整理：

- [silicon-sandbox-product-plan-v1.0.md](./silicon-sandbox-product-plan-v1.0.md)
- [silicon-sandbox-technical-solution-v1.0.md](./silicon-sandbox-technical-solution-v1.0.md)

本文目标是给出第一阶段 MVP 可直接开工的数据库设计，覆盖：

- 项目管理
- 材料管理
- 抽取结果
- Agent 配置
- 模拟运行
- 世界状态快照
- 分支与干预
- 报告中心

默认设计原则：

- PostgreSQL 作为业务主真源
- Neo4j 作为图谱分析与可视化辅助存储
- 所有模拟结果按轮次保存快照
- 第一版优先支撑案件推理与社会舆情两个 Demo

---

## 1. 核心对象

- Project：项目
- Document：材料
- Job：异步任务
- Entity：实体
- Relationship：关系
- Agent：可行动角色
- SimulationRun：一次模拟运行
- WorldState：每轮世界状态快照
- TimelineEvent：事件流
- HypothesisBranch：未来分支
- Intervention：用户干预变量
- Report：结果报告
- ScenarioTemplate：场景模板

---

## 2. PostgreSQL 表设计

## 2.1 projects

用途：项目主表，承载一次案件推理或一次舆情推演实例。

```sql
CREATE TABLE projects (
  id                  UUID PRIMARY KEY,
  code                VARCHAR(64) UNIQUE NOT NULL,
  name                VARCHAR(255) NOT NULL,
  scenario_type       VARCHAR(32) NOT NULL, -- case_reasoning / social_opinion
  status              VARCHAR(32) NOT NULL DEFAULT 'draft', -- draft/processing/ready/archived/error
  description         TEXT,
  demo_dataset_code   VARCHAR(64),
  created_by          VARCHAR(64),
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_projects_scenario_type ON projects(scenario_type);
CREATE INDEX idx_projects_status ON projects(status);
```

字段说明：

- `scenario_type`：场景类型，建议枚举值 `case_reasoning`、`social_opinion`
- `status`：项目状态，建议枚举值 `draft`、`processing`、`ready`、`archived`、`error`
- `demo_dataset_code`：内置样例数据标识

---

## 2.2 documents

用途：上传材料、示例材料与解析后的文本记录。

```sql
CREATE TABLE documents (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name                VARCHAR(255) NOT NULL,
  source_type         VARCHAR(32) NOT NULL, -- upload/demo/manual
  file_type           VARCHAR(32) NOT NULL, -- pdf/txt/md/json
  storage_path        TEXT NOT NULL,
  content_text        TEXT,
  parse_status        VARCHAR(32) NOT NULL DEFAULT 'pending', -- pending/running/success/failed
  parse_error         TEXT,
  meta_json           JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_documents_project_id ON documents(project_id);
CREATE INDEX idx_documents_parse_status ON documents(parse_status);
```

---

## 2.3 jobs

用途：统一异步任务表，兼容解析、抽取、构图、Agent 初始化、模拟、报告生成。

```sql
CREATE TABLE jobs (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  job_type            VARCHAR(32) NOT NULL, -- parse/extract/graph_sync/agent_init/simulate/report
  status              VARCHAR(32) NOT NULL DEFAULT 'queued', -- queued/running/success/failed/cancelled
  progress            NUMERIC(5,2) NOT NULL DEFAULT 0,
  request_json        JSONB NOT NULL DEFAULT '{}'::jsonb,
  result_json         JSONB NOT NULL DEFAULT '{}'::jsonb,
  error_message       TEXT,
  started_at          TIMESTAMPTZ,
  finished_at         TIMESTAMPTZ,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_jobs_project_id ON jobs(project_id);
CREATE INDEX idx_jobs_type_status ON jobs(job_type, status);
```

---

## 2.4 entities

用途：统一世界实体表，承载人物、组织、地点、事件、证据、资源等对象。

```sql
CREATE TABLE entities (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  entity_code         VARCHAR(64) NOT NULL,
  entity_type         VARCHAR(32) NOT NULL, -- person/org/place/event/evidence/resource
  name                VARCHAR(255) NOT NULL,
  summary             TEXT,
  description         TEXT,
  attrs_json          JSONB NOT NULL DEFAULT '{}'::jsonb,
  confidence_score    NUMERIC(5,4),
  source_document_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  first_seen_at       TIMESTAMPTZ,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(project_id, entity_code)
);

CREATE INDEX idx_entities_project_id ON entities(project_id);
CREATE INDEX idx_entities_type ON entities(entity_type);
```

建议 `attrs_json`：

- 人物：`role_type`、`stance`、`camp`、`risk_level`
- 组织：`org_type`、`influence_score`
- 证据：`evidence_kind`、`reliability`
- 事件：`time_label`、`location_entity_id`

---

## 2.5 relationships

用途：结构化存储实体间关系，同时作为 Neo4j 同步真源。

```sql
CREATE TABLE relationships (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  relation_code       VARCHAR(64) NOT NULL,
  from_entity_id      UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  to_entity_id        UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  relation_type       VARCHAR(64) NOT NULL, -- knows/supports/opposes/caused_by/suggests/conflicts_with
  directionality      VARCHAR(16) NOT NULL DEFAULT 'directed', -- directed/undirected
  weight              NUMERIC(8,4),
  confidence_score    NUMERIC(5,4),
  attrs_json          JSONB NOT NULL DEFAULT '{}'::jsonb,
  source_document_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(project_id, relation_code)
);

CREATE INDEX idx_relationships_project_id ON relationships(project_id);
CREATE INDEX idx_relationships_from_to ON relationships(from_entity_id, to_entity_id);
CREATE INDEX idx_relationships_type ON relationships(relation_type);
```

---

## 2.6 timeline_events

用途：统一时间线事件表，承载抽取阶段和模拟阶段的事件。

```sql
CREATE TABLE timeline_events (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id              UUID,
  branch_id           UUID,
  event_code          VARCHAR(64) NOT NULL,
  event_type          VARCHAR(32) NOT NULL, -- extracted/simulated/intervention/system
  title               VARCHAR(255) NOT NULL,
  description         TEXT,
  happened_at_label   VARCHAR(64),
  happened_at_ts      TIMESTAMPTZ,
  round_no            INT,
  importance_score    NUMERIC(5,2),
  cause_event_ids     JSONB NOT NULL DEFAULT '[]'::jsonb,
  related_entity_ids  JSONB NOT NULL DEFAULT '[]'::jsonb,
  payload_json        JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(project_id, event_code)
);

CREATE INDEX idx_timeline_events_project_id ON timeline_events(project_id);
CREATE INDEX idx_timeline_events_run_id ON timeline_events(run_id);
CREATE INDEX idx_timeline_events_branch_id ON timeline_events(branch_id);
CREATE INDEX idx_timeline_events_round_no ON timeline_events(round_no);
```

---

## 2.7 agents

用途：可行动角色配置表。

```sql
CREATE TABLE agents (
  id                   UUID PRIMARY KEY,
  project_id           UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  entity_id            UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  role_type            VARCHAR(32) NOT NULL, -- suspect/investigator/witness/spreader/official/opinion_leader
  status               VARCHAR(32) NOT NULL DEFAULT 'active',
  goals_json           JSONB NOT NULL DEFAULT '[]'::jsonb,
  beliefs_json         JSONB NOT NULL DEFAULT '[]'::jsonb,
  traits_json          JSONB NOT NULL DEFAULT '[]'::jsonb,
  knowledge_scope_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  relations_json       JSONB NOT NULL DEFAULT '[]'::jsonb,
  action_space_json    JSONB NOT NULL DEFAULT '[]'::jsonb,
  persona_json         JSONB NOT NULL DEFAULT '{}'::jsonb,
  init_source          VARCHAR(32) NOT NULL DEFAULT 'template', -- template/llm/manual
  created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(project_id, entity_id)
);

CREATE INDEX idx_agents_project_id ON agents(project_id);
CREATE INDEX idx_agents_role_type ON agents(role_type);
```

---

## 2.8 simulation_runs

用途：一次完整模拟运行记录。

```sql
CREATE TABLE simulation_runs (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  parent_run_id       UUID REFERENCES simulation_runs(id),
  based_on_branch_id  UUID,
  run_name            VARCHAR(255) NOT NULL,
  scenario_type       VARCHAR(32) NOT NULL,
  status              VARCHAR(32) NOT NULL DEFAULT 'queued', -- queued/running/success/failed
  max_rounds          INT NOT NULL DEFAULT 10,
  current_round       INT NOT NULL DEFAULT 0,
  stop_reason         VARCHAR(64), -- completed/max_rounds/manual/error
  config_json         JSONB NOT NULL DEFAULT '{}'::jsonb,
  summary_json        JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  started_at          TIMESTAMPTZ,
  finished_at         TIMESTAMPTZ
);

CREATE INDEX idx_simulation_runs_project_id ON simulation_runs(project_id);
CREATE INDEX idx_simulation_runs_status ON simulation_runs(status);
```

---

## 2.9 world_states

用途：每轮世界状态快照，支撑回放、分支和结果比对。

```sql
CREATE TABLE world_states (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id              UUID NOT NULL REFERENCES simulation_runs(id) ON DELETE CASCADE,
  branch_id           UUID,
  round_no            INT NOT NULL,
  snapshot_json       JSONB NOT NULL,
  state_hash          VARCHAR(128),
  is_checkpoint       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(run_id, branch_id, round_no)
);

CREATE INDEX idx_world_states_run_id ON world_states(run_id);
CREATE INDEX idx_world_states_branch_round ON world_states(branch_id, round_no);
```

推荐 `snapshot_json` 结构：

```json
{
  "agents": [],
  "entity_states": [],
  "relationship_deltas": [],
  "active_variables": [],
  "recent_event_ids": [],
  "metrics": {
    "suspicion_score": 0.72,
    "public_sentiment": -0.31
  }
}
```

---

## 2.10 hypothesis_branches

用途：记录从关键节点生成的未来分支。

```sql
CREATE TABLE hypothesis_branches (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id              UUID NOT NULL REFERENCES simulation_runs(id) ON DELETE CASCADE,
  parent_branch_id    UUID REFERENCES hypothesis_branches(id),
  source_state_id     UUID NOT NULL REFERENCES world_states(id) ON DELETE CASCADE,
  branch_name         VARCHAR(255) NOT NULL,
  trigger_type        VARCHAR(32) NOT NULL, -- auto/intervention/manual
  trigger_round_no    INT NOT NULL,
  trigger_reason      TEXT,
  probability_score   NUMERIC(5,4),
  risk_score          NUMERIC(5,4),
  branch_status       VARCHAR(32) NOT NULL DEFAULT 'generated', -- generated/simulated/merged/discarded
  branch_summary      JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_hypothesis_branches_run_id ON hypothesis_branches(run_id);
CREATE INDEX idx_hypothesis_branches_source_state_id ON hypothesis_branches(source_state_id);
```

---

## 2.11 interventions

用途：记录用户注入变量，包括原始输入和归一化结构。

```sql
CREATE TABLE interventions (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id              UUID REFERENCES simulation_runs(id) ON DELETE CASCADE,
  branch_id           UUID REFERENCES hypothesis_branches(id) ON DELETE CASCADE,
  target_round_no     INT,
  intervention_type   VARCHAR(32) NOT NULL, -- info_exposed/evidence_revealed/public_statement/manual_adjustment
  title               VARCHAR(255) NOT NULL,
  raw_input           TEXT NOT NULL,
  normalized_json     JSONB NOT NULL DEFAULT '{}'::jsonb,
  impact_scope_json   JSONB NOT NULL DEFAULT '{}'::jsonb,
  status              VARCHAR(32) NOT NULL DEFAULT 'pending', -- pending/applied/failed
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  applied_at          TIMESTAMPTZ
);

CREATE INDEX idx_interventions_project_id ON interventions(project_id);
CREATE INDEX idx_interventions_run_id ON interventions(run_id);
```

---

## 2.12 reports

用途：结果报告中心。

```sql
CREATE TABLE reports (
  id                  UUID PRIMARY KEY,
  project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id              UUID REFERENCES simulation_runs(id) ON DELETE CASCADE,
  branch_id           UUID REFERENCES hypothesis_branches(id) ON DELETE CASCADE,
  report_type         VARCHAR(32) NOT NULL, -- summary/causal/branch_compare/intervention
  title               VARCHAR(255) NOT NULL,
  status              VARCHAR(32) NOT NULL DEFAULT 'draft',
  report_json         JSONB NOT NULL DEFAULT '{}'::jsonb,
  markdown_content    TEXT,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_reports_project_id ON reports(project_id);
CREATE INDEX idx_reports_run_branch ON reports(run_id, branch_id);
```

---

## 2.13 scenario_templates

用途：沉淀案件推理、社会舆情两个 Demo 模板，提高初始化速度和可控性。

```sql
CREATE TABLE scenario_templates (
  id                   UUID PRIMARY KEY,
  scenario_type        VARCHAR(32) NOT NULL,
  template_code        VARCHAR(64) UNIQUE NOT NULL,
  name                 VARCHAR(255) NOT NULL,
  description          TEXT,
  rule_config_json     JSONB NOT NULL DEFAULT '{}'::jsonb,
  agent_seed_json      JSONB NOT NULL DEFAULT '{}'::jsonb,
  branch_strategy_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_scenario_templates_type ON scenario_templates(scenario_type);
```

---

## 3. 表间关系建议

- 一个 `project` 对应多个 `documents`
- 一个 `project` 对应多个 `jobs`
- 一个 `project` 对应多个 `entities` 和 `relationships`
- 一个 `entity` 可映射为一个 `agent`
- 一个 `project` 对应多个 `simulation_runs`
- 一个 `simulation_run` 对应多个 `world_states`
- 一个 `simulation_run` 对应多个 `timeline_events`
- 一个 `simulation_run` 对应多个 `hypothesis_branches`
- 一个 `intervention` 可挂在 `run` 或 `branch` 上
- 一个 `report` 对应一次主运行或一个分支结果

---

## 4. Neo4j 图模型建议

### 4.1 节点标签

- `Person`
- `Organization`
- `Place`
- `Event`
- `Evidence`
- `Resource`

### 4.2 边类型

- `KNOWS`
- `SUPPORTS`
- `OPPOSES`
- `PARTICIPATES_IN`
- `LOCATED_AT`
- `CAUSED_BY`
- `OWNS`
- `SUGGESTS`
- `CONFLICTS_WITH`

### 4.3 节点公共属性

- `id`
- `project_id`
- `entity_code`
- `name`
- `summary`
- `attrs`

### 4.4 同步原则

- PostgreSQL 成功写入后异步同步 Neo4j
- 图谱渲染、路径查询优先读 Neo4j
- 列表、详情、报告优先读 PostgreSQL
- Neo4j 同步失败不阻塞主链路，但要记录任务失败

---

## 5. 第一版建表优先顺序

建议先落以下核心表：

1. `projects`
2. `documents`
3. `jobs`
4. `entities`
5. `relationships`
6. `agents`
7. `simulation_runs`
8. `world_states`
9. `hypothesis_branches`
10. `interventions`
11. `reports`

`timeline_events` 和 `scenario_templates` 可以紧随其后补齐。
