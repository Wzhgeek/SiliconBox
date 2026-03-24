# Silicon Sandbox 引擎开发技术文档 v1.0

基于以下文档整理：

- [silicon-sandbox-product-plan-v1.0.md](./silicon-sandbox-product-plan-v1.0.md)
- [silicon-sandbox-technical-solution-v1.0.md](./silicon-sandbox-technical-solution-v1.0.md)
- [silicon-sandbox-mvp-delivery-design-v1.0.md](./silicon-sandbox-mvp-delivery-design-v1.0.md)
- [silicon-sandbox-engine-architecture-decision-v1.0.md](./silicon-sandbox-engine-architecture-decision-v1.0.md)

本文目标是为 Silicon Sandbox 第一阶段模拟引擎与 LangGraph 智能体系统提供一份可直接编码的开发规范。后续引擎相关实现应以本文为唯一规格说明；上位方案文档继续用于约束产品方向、总体技术路线和非引擎模块边界。

---

## 1. 文档目标

本文解决以下问题：

- 第一阶段模拟引擎要实现到什么范围
- 引擎核心模块如何拆分
- LangGraph 在系统中的职责边界是什么
- 引擎的核心数据结构和数据库映射如何定义
- 每轮模拟的执行流程和落库顺序如何固定
- 后续开发顺序、测试基线和验收标准是什么

本文不覆盖以下内容：

- PDF 解析与文件处理
- Neo4j 图同步
- 报告中心详细生成逻辑
- 超大规模 social simulation
- 复杂强化学习和长期自主规划

---

## 2. 第一阶段目标与边界

### 2.1 第一阶段目标

第一阶段引擎目标是打通“多 Agent 基础闭环”，支持：

- 从已有 `agents` 数据构建模拟上下文
- 多个 Agent 按轮次参与决策
- 基于规则对候选动作做过滤和裁决
- 生成结构化事件并更新世界状态
- 保存 `simulation_runs / world_states / timeline_events / hypothesis_branches`
- 支持干预后重新推演

### 2.2 第一阶段不做

- 不实现复杂记忆系统
- 不实现 LangGraph 平台化部署
- 不实现 HITL 中断审批流程
- 不实现完整推荐系统或平台环境模拟
- 不把 LLM 作为世界状态演化的直接决策者

### 2.3 总体原则

- `WorldState` 是唯一世界真源
- `RuleEngine` 控制状态推进合法性
- `LangGraph` 只负责 Agent 认知与候选动作生成
- 所有状态变化都必须通过 `EventEngine + StateUpdater`
- 每轮都必须可回放、可比较、可持久化

---

## 3. 技术选型与目录边界

### 3.1 第一阶段推荐技术栈

- API：FastAPI
- 数据层：PostgreSQL + SQLAlchemy
- 引擎核心：Python 自研 simulation core
- 智能体认知层：LangGraph
- LLM：OpenAI 兼容接口

### 3.2 推荐目录结构

```text
apps/api/app/
  simulation/
    schemas.py
    orchestrator.py
    decision_engine.py
    rule_engine.py
    event_engine.py
    state_updater.py
    branch_engine.py
  agents/
    graph_builder.py
    context_builder.py
    prompts.py
    nodes/
      observe.py
      update_beliefs.py
      plan_actions.py
      reflect_and_score.py
  services/
    simulation_service.py
```

### 3.3 目录职责约束

- `simulation/` 目录只承载引擎核心逻辑，不依赖具体模型供应商 SDK
- `agents/` 目录允许依赖 LangGraph 和 LLM SDK
- `services/` 只负责应用编排和 API 入口，不承载引擎规则逻辑
- `repositories/` 只负责持久化，不在其中写决策或规则逻辑

---

## 4. 核心对象与类型契约

本节定义第一阶段实现级数据结构。以下名称既是文档术语，也是后续代码中的推荐命名。

## 4.1 SimulationRunConfig

作用：

- 描述一次模拟运行的输入参数和执行策略

建议字段：

```json
{
  "run_name": "主世界线_v1",
  "scenario_type": "case_reasoning",
  "max_rounds": 8,
  "branching_enabled": true,
  "branch_threshold": 0.7,
  "save_every_round": true,
  "based_on_branch_id": null,
  "intervention_context": {}
}
```

必填字段：

- `scenario_type`
- `max_rounds`

第一阶段可简化字段：

- `branch_threshold`
- `save_every_round`
- `based_on_branch_id`
- `intervention_context`

数据库映射：

- 写入 `simulation_runs.config_json`

---

## 4.2 WorldStateSnapshot

作用：

- 表示某一轮完整世界状态快照

建议结构：

```json
{
  "round_no": 1,
  "agent_states": [],
  "entity_states": [],
  "relationship_deltas": [],
  "active_variables": [],
  "recent_event_ids": [],
  "metrics": {
    "suspicion_score": 0.0,
    "public_sentiment": 0.0,
    "active_agents": 0
  },
  "branch_source": null
}
```

必填字段：

- `round_no`
- `agent_states`
- `recent_event_ids`
- `metrics`

第一阶段可简化字段：

- `entity_states`
- `relationship_deltas`
- `active_variables`
- `branch_source`

数据库映射：

- 写入 `world_states.snapshot_json`

---

## 4.3 Observation

作用：

- 描述单个 Agent 在当前轮次可见的局部观察上下文

建议字段：

```json
{
  "round_no": 1,
  "visible_event_ids": [],
  "visible_events": [],
  "known_entities": [],
  "known_relations": [],
  "local_metrics": {},
  "intervention_hints": []
}
```

必填字段：

- `round_no`
- `visible_event_ids`

第一阶段可简化字段：

- `known_relations`
- `local_metrics`
- `intervention_hints`

数据库映射：

- 不直接落库
- 由 `world_states`、`timeline_events`、`agents` 运行时拼装

---

## 4.4 AgentContext

作用：

- 将 Agent 配置、局部观察和运行时约束组合成一次决策输入

建议字段：

```json
{
  "agent_id": "uuid",
  "entity_id": "uuid",
  "role_type": "suspect",
  "goals": [],
  "beliefs": [],
  "traits": [],
  "knowledge_scope": [],
  "relations": [],
  "action_space": [],
  "persona": {},
  "observation": {}
}
```

必填字段：

- `agent_id`
- `entity_id`
- `role_type`
- `goals`
- `beliefs`
- `action_space`
- `observation`

第一阶段可简化字段：

- `traits`
- `persona`

数据库映射：

- 来源于 `agents` 表和运行时 `Observation`

---

## 4.5 CandidateAction

作用：

- 表示 Agent 提出的一个结构化候选动作

建议字段：

```json
{
  "actor_agent_id": "uuid",
  "actor_entity_id": "uuid",
  "action_type": "question",
  "target_entity_id": "uuid",
  "target_event_id": null,
  "parameters": {},
  "reason": "当前线索不足，需要继续追问证人",
  "confidence": 0.81,
  "preconditions": [],
  "expected_effects": []
}
```

必填字段：

- `actor_agent_id`
- `actor_entity_id`
- `action_type`
- `reason`
- `confidence`

第一阶段可简化字段：

- `target_entity_id`
- `target_event_id`
- `parameters`
- `preconditions`
- `expected_effects`

数据库映射：

- 第一阶段不直接落库
- 通过 `EventEngine` 转为 `timeline_events`

---

## 4.6 DecisionResult

作用：

- 表示单个 Agent 一轮决策的结构化输出

建议字段：

```json
{
  "agent_id": "uuid",
  "candidate_actions": [],
  "decision_summary": "优先尝试追问证人，其次核验监控",
  "decision_confidence": 0.76
}
```

必填字段：

- `agent_id`
- `candidate_actions`

第一阶段可简化字段：

- `decision_summary`
- `decision_confidence`

数据库映射：

- 第一阶段不直接落库
- 仅作为引擎中间结果

---

## 4.7 RuleCheckResult

作用：

- 表示规则系统对候选动作的校验与裁决结果

建议字段：

```json
{
  "accepted_actions": [],
  "rejected_actions": [],
  "conflict_notes": []
}
```

必填字段：

- `accepted_actions`
- `rejected_actions`

第一阶段可简化字段：

- `conflict_notes`

数据库映射：

- 第一阶段不直接落库
- 拒绝原因可选写入 `timeline_events.payload_json`

---

## 4.8 TimelineEventPayload

作用：

- 表示结构化模拟事件及其附带上下文

建议字段：

```json
{
  "source_method": "engine_v1",
  "actor_role": "investigator",
  "action_type": "question",
  "intervention_context": {},
  "rule_notes": []
}
```

必填字段：

- `source_method`
- `action_type`

第一阶段可简化字段：

- `rule_notes`
- `intervention_context`

数据库映射：

- 写入 `timeline_events.payload_json`

---

## 4.9 SimulationStepResult

作用：

- 表示单轮模拟执行后的完整结果

建议字段：

```json
{
  "round_no": 1,
  "decision_results": [],
  "accepted_actions": [],
  "events": [],
  "next_state": {},
  "branches": []
}
```

必填字段：

- `round_no`
- `accepted_actions`
- `events`
- `next_state`

第一阶段可简化字段：

- `decision_results`
- `branches`

数据库映射：

- `events` -> `timeline_events`
- `next_state` -> `world_states`

---

## 4.10 BranchEvaluationResult

作用：

- 表示某一轮分支评估结果

建议字段：

```json
{
  "should_branch": true,
  "branches": [
    {
      "branch_name": "证据提前曝光分支",
      "trigger_type": "threshold",
      "trigger_reason": "suspicion_score 超过阈值",
      "probability_score": 0.58,
      "risk_score": 0.71
    }
  ]
}
```

必填字段：

- `should_branch`
- `branches`

第一阶段可简化字段：

- `probability_score`
- `risk_score`

数据库映射：

- 写入 `hypothesis_branches`

---

## 5. 数据库映射与持久化原则

### 5.1 主要表映射

- `agents`
  - 保存 Agent 静态配置
- `simulation_runs`
  - 保存一次完整模拟运行元数据和配置
- `world_states`
  - 保存每轮世界状态快照
- `timeline_events`
  - 保存抽取事件和模拟事件
- `hypothesis_branches`
  - 保存自动分支和干预分支
- `interventions`
  - 保存干预输入与归一化结果

### 5.2 持久化原则

- `WorldStateSnapshot` 必须每轮保存一次
- `CandidateAction` 和 `DecisionResult` 默认只存在于运行时，不直接落库
- 只有被规则接受的动作才会转为 `TimelineEvent`
- `intervention_context` 只通过 `simulation_runs.config_json` 和 `timeline_events.payload_json` 进入系统
- `hypothesis_branches` 的创建不阻断主世界线运行

### 5.3 事务边界建议

每轮推荐事务边界如下：

1. 执行一轮决策和规则裁决
2. 生成事件
3. 生成下一轮状态
4. 生成分支记录
5. 一次性提交本轮结果

这样可以保证：

- 回放数据一致
- 中途失败不会写入半轮状态
- rerun 更容易定位问题

---

## 6. 模块职责设计

## 6.1 SimulationOrchestrator

职责：

- 控制完整模拟主循环
- 读取初始状态和运行配置
- 调用 `DecisionEngine / RuleEngine / EventEngine / StateUpdater / BranchEngine`
- 管理轮次结束条件
- 决定落库顺序

输入：

- `SimulationRunConfig`
- 初始 `WorldStateSnapshot`
- 当前参与的 Agent 列表

输出：

- 完整 `simulation_run` 结果
- 每轮 `SimulationStepResult`

不得承担：

- 不得直接调用 LLM
- 不得在内部硬编码场景动作模板
- 不得绕过 RuleEngine 直接写世界状态

---

## 6.2 DecisionEngine

职责：

- 为每个 Agent 构造 `AgentContext`
- 调用 LangGraph 生成 `DecisionResult`
- 汇总全部 `CandidateAction`

输入：

- 当前 `WorldStateSnapshot`
- Agent 列表
- 可选 `intervention_context`

输出：

- `DecisionResult[]`
- 汇总后的 `CandidateAction[]`

不得承担：

- 不得直接判定动作是否合法
- 不得直接生成 `TimelineEvent`
- 不得直接更新数据库

---

## 6.3 RuleEngine

职责：

- 校验候选动作是否合法
- 处理冲突动作和优先级排序
- 输出 `RuleCheckResult`

第一阶段必须支持的基础规则：

- 时间规则：动作必须符合轮次推进顺序
- 信息规则：Agent 只能基于 `knowledge_scope` 和 `Observation` 决策
- 关系规则：冲突或联盟关系影响动作可执行性
- 动作空间规则：动作必须在 Agent `action_space` 范围内
- 资源规则：同轮关键资源不可被重复占用

第一阶段默认策略：

- 只做基础规则过滤和简单冲突裁决
- 不做复杂博弈求解
- 不做全局最优搜索

---

## 6.4 EventEngine

职责：

- 将被接受的 `CandidateAction` 转换为结构化 `TimelineEvent`
- 统一补齐事件标题、描述、重要性和 payload

事件生成原则：

- 事件必须结构化，不能只保留自由文本
- 事件必须可回放和可比较
- 事件描述可以包含自然语言，但事件类型和关键字段必须结构化

第一阶段建议事件类型：

- `simulated`
- `intervention`
- `branch_trigger`

---

## 6.5 StateUpdater

职责：

- 根据 `TimelineEvent[]` 计算下一轮 `WorldStateSnapshot`
- 更新 agent 局部状态、关键指标和最近事件引用

第一阶段必须更新的内容：

- `round_no`
- `recent_event_ids`
- `metrics`
- 必要的 `agent_states`

第一阶段可简化的内容：

- `entity_states`
- `relationship_deltas`
- 精细资源变化

核心约束：

- 只有 `StateUpdater` 有权写出下一轮 `WorldState`

---

## 6.6 BranchEngine

职责：

- 在每轮结束后评估是否生成基础分支
- 输出 `BranchEvaluationResult`

第一阶段支持的触发方式：

- 阈值触发
- 规则触发
- 干预触发

第一阶段默认策略：

- 每轮最多生成 1 到 2 条候选分支
- 只记录分支元数据，不要求同轮并行展开全部分支
- 自动分支优先由指标阈值或关键事件触发

---

## 7. LangGraph 设计规范

本节基于 `mastering-langgraph` skill，约束 Agent Graph 的实现方式。

## 7.1 LangGraph 的职责

LangGraph 负责：

- 单 Agent 认知流程编排
- 观察处理
- 信念更新
- 候选动作生成
- 候选动作反思与评分

LangGraph 不负责：

- 维护全局 `WorldState`
- 裁决动作合法性
- 直接生成最终世界状态
- 直接写数据库

## 7.2 Graph State 设计原则

- graph state 保持 raw data，不存拼好的 prompt
- 每个节点只做一件事
- 路由逻辑使用显式 conditional edges
- 如有列表累积字段，必须使用 `Annotated[..., operator.add]`

建议 graph state：

```python
class AgentGraphState(TypedDict):
    agent_context: dict
    observation: dict
    belief_updates: dict
    candidate_actions: Annotated[list[dict], operator.add]
    reflection_notes: Annotated[list[str], operator.add]
    final_decision: dict
```

## 7.3 推荐节点

第一阶段固定使用以下节点：

- `observe`
  - 读取 `AgentContext` 与 `Observation`
  - 输出归一化观察结果
- `update_beliefs`
  - 基于当前观察修正局部信念
- `plan_actions`
  - 生成结构化 `CandidateAction[]`
- `reflect_and_score`
  - 对候选动作排序、补充理由与置信度

## 7.4 路由规范

- graph 内部允许在 `update_beliefs` 后做简单条件路由
- graph routing 只用于认知流程，不用于替代引擎规则系统
- graph 最终输出必须统一收敛为 `DecisionResult`

## 7.5 Memory 策略

第一阶段默认采用轻量 memory 方案：

- LangGraph 可使用短期 `thread_id` 维持单次运行上下文
- 不要求实现复杂长期记忆
- 长期真源仍由 `agents` 和 `world_states` 提供

第一阶段默认不做：

- 专门 memory service
- 跨项目共享记忆
- graph time-travel 调试系统
- LangSmith 强依赖

## 7.6 输出规范

LangGraph 输出必须满足：

- 输出结构化 JSON 风格对象
- 不能输出仅供人阅读的自由文本作为引擎输入
- 必须能稳定映射到 `CandidateAction` 和 `DecisionResult`

---

## 8. 每轮模拟执行流程

第一阶段每轮执行流程固定如下：

1. 读取当前 `WorldStateSnapshot`
2. 选择当前可行动 Agent
3. 为每个 Agent 构造 `Observation`
4. 为每个 Agent 构造 `AgentContext`
5. 调用 LangGraph 生成 `DecisionResult[]`
6. 汇总全部 `CandidateAction[]`
7. 使用 `RuleEngine` 做合法性校验和冲突裁决
8. 使用 `EventEngine` 生成 `TimelineEvent[]`
9. 使用 `StateUpdater` 生成下一轮 `WorldStateSnapshot`
10. 使用 `BranchEngine` 判断是否生成新分支
11. 按顺序写入 `timeline_events / world_states / hypothesis_branches`
12. 判断是否进入下一轮或结束运行

### 8.1 干预处理原则

- 干预只通过显式 `intervention_context` 进入模拟主循环
- 干预可影响：
  - `Observation`
  - `RuleEngine`
  - `StateUpdater`
- 干预不能绕过引擎直接改写终态结果

### 8.2 终止条件

第一阶段支持以下终止条件：

- 达到 `max_rounds`
- 规则判定无有效动作
- 场景目标达成
- 手动停止
- 异常失败

---

## 9. 场景适配规范

第一阶段共用同一底座，按 `scenario_type` 插件化配置。

## 9.1 案件推理场景

基础角色：

- `investigator`
- `witness`
- `suspect`

建议动作类型：

- `collect`
- `verify`
- `question`
- `speak`
- `withhold`
- `hide`
- `deny`
- `contact`

建议指标：

- `suspicion_score`
- `evidence_consistency`
- `investigation_progress`

## 9.2 舆情推演场景

基础角色：

- `official`
- `opinion_leader`
- `spreader`

建议动作类型：

- `announce`
- `clarify`
- `comment`
- `broadcast`
- `repost`
- `amplify`

建议指标：

- `public_sentiment`
- `attention_level`
- `response_pressure`

### 9.3 场景插件化要求

- 公共引擎流程保持一致
- 场景差异仅体现在：
  - 动作空间
  - 规则集
  - 指标计算
  - 分支触发条件

---

## 10. 开发顺序

后续实现按以下顺序推进：

1. 定义引擎 schema/type
2. 抽离 `simulation/` 核心目录
3. 实现 `SimulationOrchestrator`
4. 实现单 Agent LangGraph graph
5. 实现 `DecisionEngine`
6. 实现 `RuleEngine`
7. 实现 `EventEngine + StateUpdater`
8. 实现 `BranchEngine`
9. 改造 `SimulationService` 接线新引擎
10. 用现有 API 验证 `run / states / events / branches` 读回

### 10.1 实施要求

- 每完成一个模块，先补最小测试再继续
- 先替换现有模板化 simulation 实现，再逐步增强规则和 graph
- 保持 API 兼容，尽量不修改现有接口形态

---

## 11. 测试基线

## 11.1 案件场景测试

- 调查者、证人、嫌疑人可在多轮中产生不同候选动作
- 不符合信息边界的动作会被规则系统拦截
- 模拟完成后可读回完整 `states` 与 `events`

## 11.2 舆情场景测试

- `official / opinion_leader / spreader` 能产生结构化传播动作
- 状态快照中可记录舆情指标
- 分支触发后可读回分支元数据

## 11.3 LangGraph 层测试

- graph 可以成功 compile
- 每个节点输出满足状态契约
- 条件路由覆盖全部路径
- 同一输入下输出为结构化动作数组
- 如使用列表累积字段，验证 `operator.add` 生效

## 11.4 引擎层测试

- 每轮都生成 `world_states`
- 每轮都生成 `timeline_events`
- rerun 时可携带 `intervention_context`
- 关键轮次可生成基础 `hypothesis_branches`

## 11.5 API 层测试

- 模拟详情接口可一致返回 run、states、events
- 干预触发 rerun 后结果可正常读回
- 分支列表接口可返回对应 run 的分支数据

---

## 12. 验收标准

第一阶段引擎验收标准如下：

- 可基于现有 Agent 数据启动一次模拟运行
- 可运行多轮，并保存每轮世界状态快照
- 可生成结构化事件流，而不是仅返回固定文案
- 可通过规则系统过滤无效动作
- 可在关键轮次生成基础分支记录
- 可在已有干预基础上执行 rerun
- 可通过现有 API 回读运行结果

如果以上条件满足，则认为第一阶段“LangGraph + 自研 simulation core” 已完成基础闭环。

---

## 13. 后续演进方向

第二阶段可逐步增强：

- 更复杂的规则编辑能力
- 更细粒度的 agent 记忆系统
- 更强的冲突裁决和资源竞争机制
- 舆情场景的平台环境建模
- 证据冲突和叙事解释增强
- LangSmith 观测与 graph 调试能力

但这些增强都不应破坏以下基础边界：

- `WorldState` 是真源
- `RuleEngine` 控制合法性
- `LangGraph` 只负责认知与候选动作生成
- 状态推进必须经过 `EventEngine + StateUpdater`

---

## 14. 最终结论

Silicon Sandbox 第一阶段引擎开发应遵循以下实现原则：

- 采用 `Python 自研 simulation core + LangGraph agent layer`
- 先完成多 Agent 基础闭环，再逐步增强复杂度
- 以结构化状态、结构化动作、结构化事件为实现主线
- 用清晰模块边界保证后续可持续演进

后续所有引擎开发应以本文为直接实现规范。
