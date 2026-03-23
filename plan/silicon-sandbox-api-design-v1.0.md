# Silicon Sandbox API 详细设计 v1.0

基于以下文档整理：

- [silicon-sandbox-product-plan-v1.0.md](./silicon-sandbox-product-plan-v1.0.md)
- [silicon-sandbox-technical-solution-v1.0.md](./silicon-sandbox-technical-solution-v1.0.md)
- [silicon-sandbox-database-design-v1.0.md](./silicon-sandbox-database-design-v1.0.md)

本文目标是给出第一阶段 MVP 可直接开工的 API 设计，优先服务两类 Demo：

- 案件推理沙盘
- 社会关系与舆情推演

---

## 1. API 设计原则

- 统一前缀使用 `/api/v1`
- 同步接口返回标准结构，异步任务返回 `job_id`
- 所有长耗时任务统一进入 `jobs`
- API 先服务 Demo 闭环，不做过度抽象
- 页面展示优先提供聚合接口，降低前端拼装成本

---

## 2. 通用规范

## 2.1 基础前缀

```text
/api/v1
```

## 2.2 统一响应格式

```json
{
  "code": 0,
  "message": "ok",
  "data": {},
  "request_id": "req_xxx"
}
```

## 2.3 异步任务响应格式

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

## 2.4 建议错误码

- `4001` 参数校验失败
- `4004` 资源不存在
- `4009` 状态不允许当前操作
- `5001` 内部处理失败
- `5002` 第三方模型调用失败

---

## 3. 项目管理接口

## 3.1 创建项目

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
- `scenario_type` 仅允许 `case_reasoning`、`social_opinion`

---

## 3.2 项目列表

`GET /api/v1/projects`

查询参数：

- `scenario_type`
- `status`
- `page`
- `page_size`

---

## 3.3 项目详情

`GET /api/v1/projects/{project_id}`

建议返回：

- 项目基础信息
- 文档数量
- 实体数量
- 关系数量
- 最新运行摘要
- 最新报告摘要

---

## 3.4 更新项目

`PATCH /api/v1/projects/{project_id}`

可更新字段：

- `name`
- `description`
- `status`

---

## 3.5 删除或归档项目

`DELETE /api/v1/projects/{project_id}`

建议第一版实现为逻辑归档。

---

## 4. 材料导入接口

## 4.1 上传文档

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

## 4.2 文档列表

`GET /api/v1/projects/{project_id}/documents`

返回字段建议：

- `id`
- `name`
- `file_type`
- `source_type`
- `parse_status`
- `created_at`

---

## 4.3 文档详情

`GET /api/v1/projects/{project_id}/documents/{document_id}`

返回建议：

- 文档基础信息
- 解析状态
- 元数据
- 文本摘要
- 错误信息

---

## 4.4 导入内置 Demo 数据

`POST /api/v1/projects/{project_id}/documents/import-demo`

请求体：

```json
{
  "demo_dataset_code": "case_demo_001"
}
```

---

## 5. 任务接口

## 5.1 查询任务状态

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

## 6. 解析与抽取接口

## 6.1 启动抽取任务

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

## 6.2 实体列表

`GET /api/v1/projects/{project_id}/entities`

查询参数：

- `entity_type`
- `keyword`
- `page`
- `page_size`

---

## 6.3 实体详情

`GET /api/v1/projects/{project_id}/entities/{entity_id}`

建议返回：

- 实体基础信息
- 来源材料
- 关联关系
- 关联事件
- 对应 Agent 信息

---

## 6.4 关系列表

`GET /api/v1/projects/{project_id}/relationships`

查询参数：

- `relation_type`
- `from_entity_id`
- `to_entity_id`

---

## 6.5 时间线列表

`GET /api/v1/projects/{project_id}/timeline`

查询参数：

- `run_id`
- `branch_id`
- `event_type`

---

## 7. 世界图谱接口

## 7.1 获取图谱渲染数据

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

## 7.2 手动同步图谱

`POST /api/v1/projects/{project_id}/graph/sync`

用途：

- 将 PostgreSQL 中的实体关系同步到 Neo4j
- 支持导入后重建图谱
- 支持开发调试和故障恢复

---

## 8. Agent 初始化与管理接口

## 8.1 初始化 Agent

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

- `entity_ids` 为空时默认按场景规则从人物实体中生成 Agent
- 案件场景默认角色：`suspect`、`investigator`、`witness`
- 舆情场景默认角色：`spreader`、`official`、`opinion_leader`

---

## 8.2 Agent 列表

`GET /api/v1/projects/{project_id}/agents`

查询参数：

- `role_type`
- `status`

---

## 8.3 Agent 详情

`GET /api/v1/projects/{project_id}/agents/{agent_id}`

建议返回：

- 对应实体信息
- goals
- beliefs
- traits
- action space
- 关系网络摘要

---

## 8.4 调整 Agent 配置

`PATCH /api/v1/projects/{project_id}/agents/{agent_id}`

可更新字段：

- `goals_json`
- `beliefs_json`
- `traits_json`
- `action_space_json`
- `persona_json`

---

## 9. 模拟运行接口

## 9.1 启动模拟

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

## 9.2 模拟列表

`GET /api/v1/projects/{project_id}/simulations`

---

## 9.3 模拟详情

`GET /api/v1/projects/{project_id}/simulations/{run_id}`

返回示例：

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

## 9.4 获取状态快照

`GET /api/v1/projects/{project_id}/simulations/{run_id}/states`

查询参数：

- `branch_id`
- `round_no`

---

## 9.5 获取模拟事件流

`GET /api/v1/projects/{project_id}/simulations/{run_id}/events`

---

## 10. 干预与分支接口

## 10.1 创建干预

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

返回体：

```json
{
  "intervention_id": "uuid",
  "status": "pending"
}
```

---

## 10.2 应用干预并产生新分支

`POST /api/v1/projects/{project_id}/interventions/{intervention_id}/apply`

请求体：

```json
{
  "new_run_name": "曝光录像后的分支"
}
```

---

## 10.3 分支列表

`GET /api/v1/projects/{project_id}/branches`

查询参数：

- `run_id`

---

## 10.4 分支详情

`GET /api/v1/projects/{project_id}/branches/{branch_id}`

---

## 10.5 分支对比

`GET /api/v1/projects/{project_id}/branches/{branch_id}/compare`

返回示例：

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

## 11. 报告中心接口

## 11.1 生成报告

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

## 11.2 报告列表

`GET /api/v1/projects/{project_id}/reports`

---

## 11.3 报告详情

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

## 12. Demo 页聚合接口

## 12.1 项目概览

`GET /api/v1/projects/{project_id}/dashboard`

返回：

- 项目摘要
- 图谱统计
- 最近模拟
- 最近报告

---

## 12.2 世界图谱页聚合

`GET /api/v1/projects/{project_id}/demo/world`

返回：

- 图谱节点边
- 关键实体摘要
- 关键事件摘要
- 证据列表

---

## 12.3 报告页聚合

`GET /api/v1/projects/{project_id}/demo/report`

返回：

- 主路径摘要
- 关键转折
- 因果链
- 分支摘要
- 干预建议

---

## 13. 第一版建议优先实现接口

建议先实现以下最小闭环接口：

1. `POST /projects`
2. `POST /projects/{project_id}/documents`
3. `POST /projects/{project_id}/documents/import-demo`
4. `POST /projects/{project_id}/extract`
5. `GET /jobs/{job_id}`
6. `GET /projects/{project_id}/graph`
7. `POST /projects/{project_id}/agents/init`
8. `GET /projects/{project_id}/agents`
9. `POST /projects/{project_id}/simulations`
10. `GET /projects/{project_id}/simulations/{run_id}`
11. `POST /projects/{project_id}/interventions`
12. `POST /projects/{project_id}/reports/generate`
13. `GET /projects/{project_id}/demo/report`
