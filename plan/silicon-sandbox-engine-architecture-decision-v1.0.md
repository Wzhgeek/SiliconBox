# Silicon Sandbox 引擎架构决策文档 v1.0

基于以下文档整理：

- [silicon-sandbox-product-plan-v1.0.md](./silicon-sandbox-product-plan-v1.0.md)
- [silicon-sandbox-technical-solution-v1.0.md](./silicon-sandbox-technical-solution-v1.0.md)
- [silicon-sandbox-mvp-delivery-design-v1.0.md](./silicon-sandbox-mvp-delivery-design-v1.0.md)

本文目标是明确 Silicon Sandbox 第一阶段模拟引擎与智能体系统的技术路线，回答以下问题：

- 模拟引擎是否应采用现成多智能体仿真框架
- LangGraph 在系统中的职责边界是什么
- 核心世界状态推进逻辑应由谁负责
- 当前阶段应优先实现哪些能力

---

## 1. 决策结论

Silicon Sandbox 第一阶段推荐采用以下路线：

- 核心模拟引擎：Python 自研 simulation core
- 智能体决策编排：LangGraph
- 规则执行与状态推进：自研 RuleEngine / EventEngine / StateUpdater / BranchEngine
- 数据持久化：PostgreSQL
- API 编排：FastAPI

不建议第一阶段将 Mesa 作为主框架，也不建议直接以 CAMEL-AI OASIS 作为系统底座。

结论摘要：

- `LangGraph + 自研 core` 是当前项目最匹配的方案
- `Mesa` 更适合经典 agent-based modeling，不是本项目的最佳主底座
- `OASIS` 更适合作为舆情传播方向的研究参考，而不是统一模拟底座

---

## 2. 决策背景

Silicon Sandbox 第一阶段并不是单纯做一个聊天式多智能体系统，而是要构建一个围绕以下对象展开的模拟底座：

- WorldState
- Agent
- TimelineEvent
- HypothesisBranch
- Intervention
- Constraint

技术方案已经明确以下原则：

- 世界状态优先
- 规则优先于生成
- LLM 作为辅助层，不直接主导模拟主循环
- 每轮必须保存状态快照，支持回放、比对和干预

因此，引擎技术选型的核心判断标准不是“哪个多智能体框架更热门”，而是：

- 是否支持世界状态作为唯一真源
- 是否支持规则优先的状态推进
- 是否支持可回放、可比较、可干预的模拟过程
- 是否支持将 LLM 限制在认知和决策辅助层
- 是否能同时服务案件推理和舆情推演两类场景

---

## 3. 选型对比

## 3.1 方案 A：LangGraph + 自研 simulation core

组成：

- 自研 `SimulationOrchestrator`
- 自研 `DecisionEngine`
- 自研 `RuleEngine`
- 自研 `EventEngine`
- 自研 `StateUpdater`
- 自研 `BranchEngine`
- LangGraph 仅用于 Agent 决策流程编排

优点：

- 与现有技术方案完全一致
- 可以严格保证 `WorldState` 是系统真源
- 可以明确控制规则、事件、状态更新和分支生成
- 可以将 LLM 能力限制在候选动作生成、信念补全、解释输出等辅助层
- 同时兼容案件推理和舆情推演，不会被某一个垂直场景锁死
- 与当前 FastAPI + PostgreSQL 的后端结构最容易对接

缺点：

- 需要自行建设引擎骨架
- 前期抽象设计要求较高
- 规则系统、状态更新和分支逻辑都要自己维护

适用性判断：

- 非常适合本项目当前阶段
- 是推荐主方案

---

## 3.2 方案 B：Mesa 作为主框架

Mesa 的典型优势在于：

- 提供 agent-based modeling 基础框架
- 提供调度器、模型容器和数据采集能力
- 适合做群体行为、传播扩散、空间移动等经典 ABM 问题

优点：

- 可以快速获得标准 ABM 的运行结构
- 对仿真轮次、agent 调度、指标采集有成熟支持
- 对规则化群体模拟较友好

缺点：

- 其核心设计目标不是 LLM 驱动的认知型智能体系统
- 不能自然提供 LangGraph 这类 agent cognition workflow
- 对本项目要求的 `WorldState / Branch / Intervention / 可解释因果链` 不是原生一等公民
- 若后续仍需接入 LangGraph 与复杂规则引擎，往往需要在 Mesa 外再包一层项目自定义引擎

适用性判断：

- 适合作为参考框架
- 不适合作为当前项目的主底座

---

## 3.3 方案 C：CAMEL-AI OASIS 思路或底座

OASIS 的优势方向在于：

- 面向大规模社交交互模拟
- 强调社交平台环境、传播动作和时间引擎
- 强调大规模 agent 行为实验

优点：

- 对社会传播、舆情扩散、平台化社交互动有较强启发
- 可为舆情场景提供动作空间、环境机制和时间推进参考
- 在大规模 agent simulation 叙事上有研究价值

缺点：

- 场景导向明显偏向社交媒体模拟
- 不适合直接承载案件推理类场景
- 世界模型更偏平台型环境，而不是本项目要求的统一 WorldState 底座
- 引入成本高，且容易把项目架构拉向单一场景

适用性判断：

- 适合作为舆情场景研究参考
- 不适合作为第一阶段统一底座

---

## 4. 推荐方案的核心边界

推荐采用：

- `LangGraph + 自研 simulation core`

但必须严格控制职责边界。

### 4.1 LangGraph 的职责

LangGraph 负责：

- 编排单个 Agent 的决策流程
- 处理观察输入、短期记忆、信念更新和候选动作生成
- 组织 LLM 调用、工具调用和反思步骤
- 输出结构化决策结果，例如候选动作列表、动作理由、置信度

LangGraph 不负责：

- 维护全局 WorldState
- 决定哪些事件真正发生
- 绕过规则系统直接更新世界状态
- 直接生成分支和最终世界线

换言之，LangGraph 是认知层，不是世界层。

### 4.2 自研 simulation core 的职责

自研引擎负责：

- 维护当前轮次的 WorldState
- 决定当前可行动 Agent 集合
- 收集和汇总每个 Agent 的候选动作
- 调用 RuleEngine 做约束过滤
- 通过 EventEngine 将有效动作转为结构化事件
- 通过 StateUpdater 写出下一轮状态
- 通过 BranchEngine 评估是否生成新分支
- 统一持久化 `simulation_runs / world_states / timeline_events / hypothesis_branches`

换言之，世界演化的真相只能由 simulation core 决定。

---

## 5. 推荐架构

建议采用以下分层：

### 5.1 API 与应用层

职责：

- 接收启动模拟、查询进度、应用干预等请求
- 调度一次完整 simulation run
- 返回回放、时间线和分支查询结果

推荐技术：

- FastAPI

### 5.2 Simulation Core 层

职责：

- 模拟主循环
- 规则裁决
- 事件生成
- 状态推进
- 分支评估

推荐技术：

- Python 自研模块

核心模块建议：

- `simulation/orchestrator.py`
- `simulation/decision_engine.py`
- `simulation/rule_engine.py`
- `simulation/event_engine.py`
- `simulation/state_updater.py`
- `simulation/branch_engine.py`

### 5.3 Agent Cognition 层

职责：

- 单 agent 的认知推理和动作规划
- 结合目标、信念、知识边界、关系网络和当前观察生成候选动作

推荐技术：

- LangGraph
- OpenAI 兼容 LLM API

核心模块建议：

- `agents/graph_builder.py`
- `agents/nodes/observe.py`
- `agents/nodes/update_beliefs.py`
- `agents/nodes/plan_actions.py`
- `agents/nodes/reflect.py`

### 5.4 Persistence 层

职责：

- 保存项目、Agent、模拟运行、世界状态、事件、分支、干预
- 为回放、对比和报告提供数据基础

推荐技术：

- PostgreSQL
- SQLAlchemy

---

## 6. 引擎运行流程建议

推荐每轮执行流程如下：

1. 读取当前 `WorldState`
2. 依据规则选出当前可行动 Agent
3. 为每个 Agent 构造局部观察上下文
4. 通过 LangGraph 生成候选动作
5. 汇总全部候选动作
6. 使用 `RuleEngine` 过滤非法或冲突动作
7. 使用 `EventEngine` 将通过校验的动作转为 `TimelineEvent`
8. 使用 `StateUpdater` 计算下一轮 `WorldState`
9. 使用 `BranchEngine` 评估是否生成 `HypothesisBranch`
10. 持久化状态、事件和分支
11. 进入下一轮或结束运行

核心原则：

- Agent 可以提出动作建议
- 规则系统决定动作是否有效
- 只有状态更新器能写出下一轮世界状态

---

## 7. 为什么不推荐 Mesa 作为主底座

本项目不是纯粹的经典 ABM 项目，原因如下：

- 本项目需要明确的 `WorldState` 快照和事件链
- 本项目要求分支未来和用户干预是一等能力
- 本项目需要 LLM 参与 Agent 认知，但不能接管世界演化
- 本项目要兼容案件推理和舆情传播两个差异明显的场景

Mesa 更适合作为以下内容的参考来源：

- agent 调度方式
- 仿真指标采集
- 实验管理思路

但若将其作为主框架，会出现以下风险：

- 核心业务语义被 ABM 通用抽象稀释
- LangGraph 与规则引擎需要在 Mesa 外额外封装
- 分支、干预、可解释事件链等能力仍需自行重写

因此，不建议用 Mesa 作为第一阶段底座。

---

## 8. 为什么不推荐 OASIS 作为主底座

OASIS 的主要价值在于：

- 大规模 social simulation
- 社交平台交互动作
- 平台环境、时间引擎和推荐机制

这对本项目中的舆情场景有借鉴意义，但存在明显局限：

- 过于偏向社交媒体语境
- 不适合案件推理这种证据链和角色博弈更强的场景
- 容易把统一底座演化成单一平台模拟器

因此，OASIS 更适合：

- 作为舆情传播场景的动作空间设计参考
- 作为时间引擎和环境服务器设计参考
- 作为第二阶段大规模社会模拟的研究方向

不适合作为第一阶段统一引擎底座。

---

## 9. 第一阶段实施建议

第一阶段建议严格聚焦以下能力：

### 9.1 必做能力

- 完成 `SimulationOrchestrator` 最小版
- 完成 `DecisionEngine` 抽象层
- 用 LangGraph 实现单 Agent 候选动作生成
- 完成 `RuleEngine` 基础规则版
- 完成 `EventEngine + StateUpdater`
- 完成 `BranchEngine` 最小版
- 将结果写入 `simulation_runs / world_states / timeline_events / hypothesis_branches`

### 9.2 可暂缓能力

- PDF 解析
- Neo4j 图同步
- 大规模 social simulation
- 复杂 RL 或长期自主规划
- 超大规模 agent 并行优化

### 9.3 技术收敛原则

- 先保证小规模、多轮次、可回放
- 先保证规则清晰，再增强 LLM 自主性
- 先做结构化动作和结构化事件，不做自由文本世界演化
- 先服务两个 Demo 的闭环，不为远期超大规模场景过早设计

---

## 10. 推荐目录结构

建议后端后续将引擎模块整理为：

```text
apps/api/app/
  simulation/
    orchestrator.py
    decision_engine.py
    rule_engine.py
    event_engine.py
    state_updater.py
    branch_engine.py
    schemas.py
  agents/
    graph_builder.py
    context_builder.py
    prompts.py
    nodes/
      observe.py
      update_beliefs.py
      plan_actions.py
      reflect.py
  services/
    simulation_service.py
    agent_service.py
```

职责约束：

- `simulation/` 目录不依赖具体 LLM SDK
- `agents/` 目录可依赖 LangGraph 和 LLM
- `services/` 负责面向 API 的编排，不承载引擎核心逻辑

---

## 11. 后续演进路线

第二阶段可考虑：

- 从 Mesa 吸收更成熟的实验管理或调度思路
- 从 OASIS 吸收舆情传播和平台环境建模能力
- 在舆情场景中增加推荐机制、传播衰减和群体反应模型
- 在案件场景中增强证据冲突推理和角色博弈规则
- 将 LangGraph 扩展为支持更复杂的多步认知链和工具调用

但这些演进都不应破坏第一阶段的基础边界：

- WorldState 是真源
- 规则系统控制状态推进
- LangGraph 只负责认知与决策辅助

---

## 12. 最终决策

Silicon Sandbox 第一阶段正式推荐采用：

- `FastAPI + PostgreSQL + Python 自研 Simulation Core + LangGraph Agent Layer`

不推荐作为第一阶段主底座：

- `Mesa`
- `CAMEL-AI OASIS`

采用原则：

- 用自研 core 保证世界状态、规则系统、分支和干预能力
- 用 LangGraph 提升 Agent 决策编排能力
- 用清晰的模块边界保证后续可以吸收 Mesa 或 OASIS 的局部能力，而不被其架构绑定

这一路线最符合现有技术方案，也最适合当前 Demo 阶段的产品目标和工程现实。
