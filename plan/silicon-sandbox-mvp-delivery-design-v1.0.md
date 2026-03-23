# Silicon Sandbox MVP 可开工设计 v1.0

基于以下文档整理：

- [silicon-sandbox-product-plan-v1.0.md](./silicon-sandbox-product-plan-v1.0.md)
- [silicon-sandbox-technical-solution-v1.0.md](./silicon-sandbox-technical-solution-v1.0.md)

本文目标是把现有产品设计和技术方案进一步落到可直接开工的三类交付物：

- 数据库表结构设计
- API 详细设计
- Demo 开发任务拆解表

默认技术栈沿用现有方案：

- 前端：Next.js + Tailwind CSS + shadcn/ui + Cytoscape.js + ECharts
- 后端：FastAPI + Celery + Redis
- 数据层：PostgreSQL + Neo4j
- AI 与抽取：PyMuPDF / unstructured / spaCy / OpenAI 兼容接口

---

## 1. 设计边界与落地原则

### 1.1 本文覆盖范围

第一阶段仅覆盖两个 Demo 场景：

- Demo A：案件推理沙盘
- Demo B：社会关系与舆情推演

### 1.2 MVP 落地原则

- PostgreSQL 作为业务主真源
- Neo4j 作为图关系分析与图谱展示加速层
- 世界状态按轮次保存快照，保证可回放、可对比、可分支
- LLM 负责抽取、补全、解释和报告，不直接主导模拟主循环
- 模拟先采用规则驱动加模板决策，不做复杂强化学习
- API 优先服务 Demo 闭环，而不是一次性设计完整平台

### 1.3 第一版推荐闭环

建议第一版严格收敛到以下闭环：

1. 创建项目
2. 上传或导入材料
3. 解析并抽取实体、关系、事件、证据
4. 展示世界图谱
5. 初始化 Agent
6. 运行模拟
7. 生成主路径和备选分支
8. 生成报告
9. 发起干预并重新推演

---

## 2. 数据库表结构设计

## 2.1 总体设计说明

数据库建议采用 PostgreSQL 作为结构化业务数据主存储，Neo4j 作为图谱辅助存储。

PostgreSQL 承担：

- 项目管理
- 文档管理
- 抽取结果
- Agent 配置
- 模拟任务
- 世界状态快照
- 分支与干预
- 报告中心

Neo4j 承担：

- 实体节点与关系边查询
- 路径分析
- 图谱渲染加速
- 中心节点和关系传播分析

### 2.1.1 核心业务对象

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

## 2.2 PostgreSQL 表设计

## 2.2.1 projects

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

- `scenario_type`：场景类型，建议枚举值为 `case_reasoning`、`social_opinion`
- `status`：项目状态，建议枚举值为 `draft`、`processing`、`ready`、`archived`、`error`
- `demo_dataset_code`：内置样例数据标识，用于 Demo 快速初始化

---

## 2.2.2 documents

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

字段说明：

- `source_type`：材料来源，区分用户上传、内置示例、人工录入
- `content_text`：解析出的纯文本，为抽取层直接输入
- `meta_json`：文件页数、大小、来源标签等扩展信息

---

## 2.2.3 jobs

用途：统一异步任务表，用于替代分散任务表，兼容解析、抽取、构图、Agent 初始化、模拟、报告生成。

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

建议：

- `request_json` 保存请求参数快照，便于重试和审计
- `result_json` 保存阶段结果摘要，避免所有页面都回读细表

---

## 2.2.4 entities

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

建议 `attrs_json` 典型字段：

- 人物：`role_type`、`stance`、`camp`、`risk_level`
- 组织：`org_type`、`influence_score`
- 证据：`evidence_kind`、`reliability`
- 事件：`time_label`、`location_entity_id`

---

## 2.2.5 relationships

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

## 2.2.6 timeline_events

用途：统一时间线事件表，既可承载材料抽取出的原始事件，也可承载模拟阶段生成的事件。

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

## 2.2.7 agents

用途：可行动角色配置表，承载角色目标、信念、知识边界、动作空间等。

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

## 2.2.8 simulation_runs

用途：一次完整模拟运行记录，可基于主世界线或某个分支再次启动。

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

## 2.2.9 world_states

用途：每轮世界状态快照，支撑回放、分支生成和结果比对。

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

## 2.2.10 hypothesis_branches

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

## 2.2.11 interventions

用途：记录用户注入的变量，包括原始输入和归一化结构。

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

## 2.2.12 reports

用途：结果报告中心，支持主报告、分支报告、干预报告和对比报告。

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

## 2.2.13 scenario_templates

用途：用于沉淀案件推理、社会舆情两类 Demo 模板，提高初始化速度和可控性。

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

## 2.3 表间关系建议

主关系链路如下：

- 一个 `project` 可以有多个 `documents`
- 一个 `project` 可以有多个 `jobs`
- 一个 `project` 可以有多个 `entities` 和 `relationships`
- 一个 `entity` 可以对应零个或一个 `agent`
- 一个 `project` 可以有多个 `simulation_runs`
- 一个 `simulation_run` 可以有多个 `world_states`
- 一个 `simulation_run` 可以产生多个 `timeline_events`
- 一个 `simulation_run` 可以产生多个 `hypothesis_branches`
- 一个 `intervention` 可以作用在 `run` 或 `branch`
- 一个 `report` 对应一个 `run` 或某个 `branch`

---

## 2.4 Neo4j 图模型建议

### 2.4.1 节点类型

- `Person`
- `Organization`
- `Place`
- `Event`
- `Evidence`
- `Resource`

### 2.4.2 边类型

- `KNOWS`
- `SUPPORTS`
- `OPPOSES`
- `PARTICIPATES_IN`
- `LOCATED_AT`
- `CAUSED_BY`
- `OWNS`
- `SUGGESTS`
- `CONFLICTS_WITH`

### 2.4.3 节点公共属性

- `id`
- `project_id`
- `entity_code`
- `name`
- `summary`
- `attrs`

### 2.4.4 同步原则

- PostgreSQL 成功写入后异步同步 Neo4j
- 图谱查询优先读 Neo4j
- 列表、详情、报告优先读 PostgreSQL
- 若 Neo4j 同步失败，不阻塞主链路，但要记录 `graph_sync` 任务失败状态

---

## 3. API 详细设计

## 3.1 接口规范

### 3.1.1 统一前缀

建议统一前缀：

```text
/api/v1
```

### 3.1.2 统一响应格式

```json
{
  "code": 0,
  "message": "ok",
  "data": {},
  "request_id": "req_xxx"
}
```

### 3.1.3 异步任务响应格式

```json
{
  "code": 0,
  "message": "accepted",
  "data": {
    "job_id": "uuid",
    "status": "queued"
  }
}
```

---

## 3.2 项目管理接口

## 3.2.1 创建项目

`POST /api/v1/projects`

请求体：

```json
{
  "name": "校园失踪案推理",
  "scenario_type": "case_reasoning",
  "description": "用于路演的案件推理样例",
  "demo_dataset_code": "case_demo_001"
}
```

返回体：

```json
{
  "id": "uuid",
  "name": "校园失踪案推理",
  "scenario_type": "case_reasoning",
  "status": "draft",
  "created_at": "2026-03-23T10:00:00Z"
}
```

校验规则：

- `name` 必填
- `scenario_type` 必须为 `case_reasoning` 或 `social_opinion`

---

## 3.2.2 项目列表

`GET /api/v1/projects`

查询参数：

- `scenario_type`
- `status`
- `page`
- `page_size`

---

## 3.2.3 项目详情

`GET /api/v1/projects/{project_id}`

返回建议包含：

- 项目基础信息
- 文档数量
- 实体数量
- 关系数量
- 最新模拟运行摘要
- 最新报告摘要

---

## 3.2.4 更新项目

`PATCH /api/v1/projects/{project_id}`

可更新字段：

- `name`
- `description`
- `status`

---

## 3.2.5 删除或归档项目

`DELETE /api/v1/projects/{project_id}`

建议第一版优先实现逻辑归档，不做物理删除。

---

## 3.3 材料导入接口

## 3.3.1 上传文档

`POST /api/v1/projects/{project_id}/documents`

请求类型：`multipart/form-data`

字段：

- `file`
- `source_type`
- `name`

返回体：

```json
{
  "document_id": "uuid",
  "parse_status": "pending"
}
```

---

## 3.3.2 文档列表

`GET /api/v1/projects/{project_id}/documents`

返回字段建议：

- `id`
- `name`
- `file_type`
- `source_type`
- `parse_status`
- `created_at`

---

## 3.3.3 文档详情

`GET /api/v1/projects/{project_id}/documents/{document_id}`

返回字段建议：

- 文档基础信息
- `content_text` 摘要
- `meta_json`
- 解析状态
- 错误信息

---

## 3.3.4 导入内置 Demo 数据

`POST /api/v1/projects/{project_id}/documents/import-demo`

请求体：

```json
{
  "demo_dataset_code": "case_demo_001"
}
```

用途：

- 快速导入案件样例材料
- 快速导入舆情样例材料

---

## 3.4 解析与抽取接口

## 3.4.1 启动抽取任务

`POST /api/v1/projects/{project_id}/extract`

请求体：

```json
{
  "document_ids": ["uuid1", "uuid2"],
  "options": {
    "extract_entities": true,
    "extract_relationships": true,
    "extract_timeline": true,
    "llm_enhance": true
  }
}
```

返回：异步 `job_id`

---

## 3.4.2 查询任务状态

`GET /api/v1/jobs/{job_id}`

返回体：

```json
{
  "id": "uuid",
  "job_type": "extract",
  "status": "running",
  "progress": 65,
  "result_json": {}
}
```

---

## 3.4.3 实体列表

`GET /api/v1/projects/{project_id}/entities`

查询参数：

- `entity_type`
- `keyword`
- `page`
- `page_size`

---

## 3.4.4 实体详情

`GET /api/v1/projects/{project_id}/entities/{entity_id}`

建议返回：

- 实体基础信息
- 来源材料
- 关联关系
- 关联事件
- 若存在，对应 Agent 信息

---

## 3.4.5 关系列表

`GET /api/v1/projects/{project_id}/relationships`

查询参数：

- `relation_type`
- `from_entity_id`
- `to_entity_id`

---

## 3.4.6 时间线列表

`GET /api/v1/projects/{project_id}/timeline`

查询参数：

- `run_id`
- `branch_id`
- `event_type`

---

## 3.5 世界图谱接口

## 3.5.1 获取图谱渲染数据

`GET /api/v1/projects/{project_id}/graph`

查询参数：

- `view=full|core`
- `entity_types=person,org,event`
- `max_nodes=100`

返回体：

```json
{
  "nodes": [
    {
      "id": "entity_uuid",
      "label": "张三",
      "type": "person",
      "attrs": {
        "role_type": "suspect"
      }
    }
  ],
  "edges": [
    {
      "id": "rel_uuid",
      "source": "entity_uuid_1",
      "target": "entity_uuid_2",
      "type": "knows",
      "weight": 0.8
    }
  ],
  "stats": {
    "node_count": 28,
    "edge_count": 47
  }
}
```

---

## 3.5.2 手动同步图谱

`POST /api/v1/projects/{project_id}/graph/sync`

用途：

- 将 PostgreSQL 中的实体与关系同步到 Neo4j
- 用于导入后重建图谱
- 用于开发调试和故障恢复

---

## 3.6 Agent 初始化与管理接口

## 3.6.1 初始化 Agent

`POST /api/v1/projects/{project_id}/agents/init`

请求体：

```json
{
  "template_code": "case_default_v1",
  "entity_ids": [],
  "options": {
    "use_llm_for_goals": true,
    "use_llm_for_beliefs": true
  }
}
```

说明：

- `entity_ids` 为空时默认按场景规则从全部人物实体中生成 Agent
- 案件场景默认角色可包含：`suspect`、`investigator`、`witness`
- 舆情场景默认角色可包含：`spreader`、`official`、`opinion_leader`

---

## 3.6.2 Agent 列表

`GET /api/v1/projects/{project_id}/agents`

查询参数：

- `role_type`
- `status`

---

## 3.6.3 Agent 详情

`GET /api/v1/projects/{project_id}/agents/{agent_id}`

建议返回：

- 对应实体信息
- goals
- beliefs
- traits
- action space
- 关系网络摘要

---

## 3.6.4 调整 Agent 配置

`PATCH /api/v1/projects/{project_id}/agents/{agent_id}`

可更新字段：

- `goals_json`
- `beliefs_json`
- `traits_json`
- `action_space_json`
- `persona_json`

用途：

- 增强调试效率
- 支持路演时手工修正角色设定

---

## 3.7 模拟运行接口

## 3.7.1 启动模拟

`POST /api/v1/projects/{project_id}/simulations`

请求体：

```json
{
  "run_name": "主世界线_v1",
  "template_code": "case_default_v1",
  "max_rounds": 8,
  "based_on_branch_id": null,
  "config": {
    "branching_enabled": true,
    "branch_threshold": 0.7,
    "save_every_round": true
  }
}
```

返回：

- `job_id`
- `run_id`

---

## 3.7.2 模拟列表

`GET /api/v1/projects/{project_id}/simulations`

返回字段建议：

- `id`
- `run_name`
- `status`
- `current_round`
- `max_rounds`
- `created_at`

---

## 3.7.3 模拟详情

`GET /api/v1/projects/{project_id}/simulations/{run_id}`

返回体示例：

```json
{
  "id": "run_uuid",
  "status": "running",
  "current_round": 4,
  "max_rounds": 8,
  "summary": {
    "main_path_confidence": 0.74,
    "generated_branch_count": 2
  }
}
```

---

## 3.7.4 获取状态快照

`GET /api/v1/projects/{project_id}/simulations/{run_id}/states`

查询参数：

- `branch_id`
- `round_no`

---

## 3.7.5 获取模拟事件流

`GET /api/v1/projects/{project_id}/simulations/{run_id}/events`

用途：

- 驱动时间线回放
- 驱动运行日志
- 驱动转折点展示

---

## 3.8 干预与分支接口

## 3.8.1 创建干预

`POST /api/v1/projects/{project_id}/interventions`

请求体：

```json
{
  "run_id": "run_uuid",
  "branch_id": null,
  "target_round_no": 3,
  "intervention_type": "evidence_revealed",
  "title": "关键监控录像提前曝光",
  "raw_input": "在第3轮前，让调查者公开监控录像片段"
}
```

返回：

```json
{
  "intervention_id": "uuid",
  "status": "pending"
}
```

---

## 3.8.2 应用干预并产生新分支

`POST /api/v1/projects/{project_id}/interventions/{intervention_id}/apply`

请求体：

```json
{
  "new_run_name": "曝光录像后的分支"
}
```

---

## 3.8.3 分支列表

`GET /api/v1/projects/{project_id}/branches`

查询参数：

- `run_id`

---

## 3.8.4 分支详情

`GET /api/v1/projects/{project_id}/branches/{branch_id}`

建议返回：

- 分支触发原因
- 分支概率
- 风险分
- 分支摘要

---

## 3.8.5 分支对比

`GET /api/v1/projects/{project_id}/branches/{branch_id}/compare`

返回体示例：

```json
{
  "base_branch_id": "main",
  "target_branch_id": "branch_uuid",
  "diff": {
    "changed_agents": [],
    "changed_events": [],
    "changed_metrics": {
      "suspicion_score": {
        "base": 0.41,
        "target": 0.78
      }
    }
  }
}
```

---

## 3.9 报告中心接口

## 3.9.1 生成报告

`POST /api/v1/projects/{project_id}/reports/generate`

请求体：

```json
{
  "run_id": "run_uuid",
  "branch_id": null,
  "report_type": "summary"
}
```

---

## 3.9.2 报告列表

`GET /api/v1/projects/{project_id}/reports`

---

## 3.9.3 报告详情

`GET /api/v1/projects/{project_id}/reports/{report_id}`

推荐 `report_json` 结构：

```json
{
  "summary": "最可能的事件链是……",
  "main_path": [],
  "key_turning_points": [],
  "causal_chain": [],
  "intervention_suggestions": [],
  "confidence_explanation": {
    "score": 0.74,
    "factors": []
  }
}
```

---

## 3.10 Demo 页聚合接口

为降低前端开发复杂度，建议增加以下聚合接口。

## 3.10.1 项目概览

`GET /api/v1/projects/{project_id}/dashboard`

返回：

- 项目摘要
- 图谱统计
- 最近模拟
- 最近报告

---

## 3.10.2 世界图谱页聚合

`GET /api/v1/projects/{project_id}/demo/world`

返回：

- 图谱节点边
- 关键实体摘要
- 关键事件摘要
- 证据列表

---

## 3.10.3 报告页聚合

`GET /api/v1/projects/{project_id}/demo/report`

返回：

- 主路径摘要
- 关键转折
- 因果链
- 分支摘要
- 干预建议

---

## 4. Demo 开发任务拆解表

## 4.1 任务拆解原则

- 按“先打通主链路，再补强展示”的顺序推进
- 前后端尽量并行
- 优先保证路演闭环，不优先追求复杂算法最优
- 所有任务都围绕两个内置 Demo 数据集验证

---

## 4.2 任务拆解表

| 模块 | 任务 | 产出 | 依赖 | 优先级 | 预估 |
|---|---|---|---|---|---|
| 0. 项目初始化 | 建 monorepo、环境变量、Docker、本地启动脚手架 | 项目骨架 | 无 | P0 | 1 天 |
| 0. 项目初始化 | 接通 PostgreSQL、Redis、Neo4j 本地环境 | 基础基础设施 | 无 | P0 | 0.5 天 |
| 1. 后端基础 | 建 FastAPI 框架、统一响应体、异常处理中间件 | API 骨架 | 0 | P0 | 1 天 |
| 1. 后端基础 | 建 SQLAlchemy/Pydantic 模型和迁移脚本 | 数据库可落地 | 0 | P0 | 1.5 天 |
| 1. 后端基础 | 完成文件上传与本地存储能力 | 文档上传能力 | 0 | P0 | 0.5 天 |
| 2. 项目管理 | 完成 `projects/documents/jobs` 接口 | 基础业务闭环 | 1 | P0 | 1 天 |
| 2. 项目管理 | 完成内置 demo 数据导入器 | 一键导入示例材料 | 2 | P0 | 1 天 |
| 3. 文档解析 | 接入 PDF/TXT/MD 解析器 | 文本抽取 | 2 | P0 | 1 天 |
| 3. 文档解析 | 建 parse -> extract -> normalize 编排流程 | 抽取主链路 | 3 | P0 | 1.5 天 |
| 3. 文档解析 | 定义实体/关系/事件 JSON Schema | 结构化标准 | 3 | P0 | 0.5 天 |
| 3. 文档解析 | 完成 LLM 抽取 Prompt 和结果校验器 | 稳定抽取 | 3 | P0 | 1.5 天 |
| 3. 文档解析 | 将抽取结果写入 PostgreSQL，并异步同步 Neo4j | 图谱入库 | 3 | P0 | 1 天 |
| 4. 图谱展示 | 完成 `entities/relationships/graph/timeline` 接口 | 图谱数据源 | 3 | P0 | 1 天 |
| 4. 图谱展示 | 完成 Cytoscape 世界图谱页面 | 路演核心页面 | 4 | P0 | 1.5 天 |
| 4. 图谱展示 | 完成实体详情抽屉、证据列表、事件侧栏 | 图谱联动 | 4 | P1 | 1 天 |
| 5. Agent 初始化 | 建 `scenario_templates` 配置与模板数据 | 双场景模板 | 3 | P0 | 1 天 |
| 5. Agent 初始化 | 从实体初始化 Agent | Agent 列表和配置 | 5 | P0 | 1 天 |
| 5. Agent 初始化 | 用 LLM 补全 goals/beliefs/traits | 角色行为基础 | 5 | P1 | 1 天 |
| 5. Agent 初始化 | 提供 Agent 查看和手调接口 | Demo 可控性增强 | 5 | P1 | 0.5 天 |
| 6. 模拟引擎 | 完成 SimulationOrchestrator 最小版 | 模拟主循环 | 5 | P0 | 1.5 天 |
| 6. 模拟引擎 | 完成 DecisionEngine 规则打分版 | 候选动作生成 | 6 | P0 | 1.5 天 |
| 6. 模拟引擎 | 完成 RuleEngine 基础规则版 | 时间/信息/关系约束 | 6 | P0 | 1 天 |
| 6. 模拟引擎 | 完成 EventEngine + StateUpdater | 事件生成与状态更新 | 6 | P0 | 1.5 天 |
| 6. 模拟引擎 | 写入 `simulation_runs/world_states/timeline_events` | 可回放可审计 | 6 | P0 | 1 天 |
| 7. 分支与干预 | 完成 BranchEngine 最小版 | 自动生成 1 到 2 条分支 | 6 | P1 | 1 天 |
| 7. 分支与干预 | 完成干预归一化与 apply 流程 | 重新推演能力 | 7 | P0 | 1 天 |
| 7. 分支与干预 | 完成分支对比接口 | 差异展示 | 7 | P1 | 0.5 天 |
| 8. 报告中心 | 定义报告 JSON Schema 和生成器 | 统一报告格式 | 6,7 | P0 | 0.5 天 |
| 8. 报告中心 | 完成 LLM 报告生成与置信度说明 | 报告内容输出 | 8 | P0 | 1 天 |
| 8. 报告中心 | 完成报告页与导出按钮 | 路演结果展示 | 8 | P1 | 1 天 |
| 9. 前端壳子 | 完成首页、项目页、上传页、导航骨架 | 产品主流程 | 0,2 | P0 | 1.5 天 |
| 9. 前端壳子 | 完成模拟运行页：轮次、角色状态、日志流 | “世界会动”展示 | 6 | P0 | 1.5 天 |
| 9. 前端壳子 | 完成分支对比页 | 分支对比展示 | 7 | P1 | 1 天 |
| 10. 质量与路演 | 打磨两套 demo 数据 | 两个场景完整闭环 | 全部 | P0 | 1 天 |
| 10. 质量与路演 | 接口联调、异常兜底、loading 优化 | 路演稳定性 | 全部 | P0 | 1 天 |
| 10. 质量与路演 | 配置默认入口和演示脚本 | 一键演示 | 全部 | P0 | 0.5 天 |

---

## 4.3 推荐排期

### 第 1 周

- 完成项目骨架
- 完成数据库迁移
- 打通项目创建、文档上传、任务查询
- 完成 Demo 数据导入

### 第 2 周

- 完成文档解析与抽取
- 完成 PostgreSQL 写入与 Neo4j 同步
- 完成世界图谱页

### 第 3 周

- 完成 Agent 初始化
- 完成模拟主循环
- 完成时间线、状态快照与日志展示

### 第 4 周

- 完成分支与干预
- 完成报告中心
- 完成前端整体验证
- 完成案件与舆情两套路演数据打磨

---

## 5. 开工优先级建议

建议按以下顺序开工：

1. 先落 10 张核心表：
   - `projects`
   - `documents`
   - `jobs`
   - `entities`
   - `relationships`
   - `agents`
   - `simulation_runs`
   - `world_states`
   - `hypothesis_branches`
   - `interventions`
   - `reports`
2. 再打通主链路：
   - 创建项目
   - 上传或导入材料
   - 抽取入库
   - 图谱查询
3. 接着完成最小模拟闭环：
   - Agent 初始化
   - 启动模拟
   - 保存状态快照
   - 输出时间线
4. 最后补齐：
   - 干预
   - 分支
   - 报告
   - 路演页面细节

---

## 6. 建议的第一版收敛范围

为了保证 4 到 8 周内稳定交付，建议第一版主动收敛：

- 仅支持 `pdf`、`txt`、`md`
- 仅支持 `case_reasoning` 和 `social_opinion`
- 抽取先追求结构化稳定，不追求一次性全自动高准确
- 模拟先做规则打分和模板动作，不做重型自主规划
- 分支先固定“主路径 + 2 条候选分支”
- 报告先输出固定五段：
  - 摘要
  - 关键角色
  - 关键转折
  - 因果链
  - 干预建议

---

## 7. 下一步建议

如果要继续往可编码推进，建议下一步直接产出以下两份文件：

1. `PostgreSQL` 完整建表 SQL
2. `FastAPI` 的 Pydantic Schema 和路由骨架

这样可以从方案直接过渡到工程实现。
