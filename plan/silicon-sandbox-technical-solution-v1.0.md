# Silicon Sandbox 技术方案文档 v1.0

## 1. 文档目标

本文档定义 Silicon Sandbox 第一阶段可落地、可快速实现、可用于路演展示的技术实现方案。目标不是一次性构建最终形态的平台，而是在 4 到 8 周内完成一个具备演示价值、可扩展、可持续迭代的 MVP 系统。

该系统聚焦两类首发 Demo 场景：

- 案件推理沙盘
- 社会关系与舆情推演沙盘

第二阶段再扩展到赛事预测、政策推演、组织演化等场景。

## 2. 建设目标

### 2.1 业务目标

- 支持导入文本、PDF、剧情材料、案件材料、事件材料
- 自动抽取角色、组织、地点、事件、证据、关系
- 自动构建可视化世界图谱
- 初始化多智能体角色
- 基于规则和状态驱动完成多轮模拟
- 输出主世界线、备选分支、因果解释和干预建议
- 具备路演级前端展示效果

### 2.2 技术目标

- 第一版 4 到 8 周可落地
- 核心模块边界清晰，支持后续自研替换
- LLM 不直接承担世界状态演化主逻辑
- 支持多场景复用统一世界模型
- 支持后续接入更强推理引擎、规则引擎、图数据库和数据源

## 3. 总体设计原则

- 世界状态优先：系统围绕 World State 建模，而不是围绕某个社交平台建模
- 规则优先于生成：规则、约束、事件机制先于 LLM 自由生成
- LLM 作为辅助层：用于抽取、补全、解释和报告，不直接主导模拟主循环
- 场景插件化：案件推理、社会传播、赛事预测共用底座，不共用硬编码业务逻辑
- 可视化优先：第一版必须保证图谱、时间线、分支结果可展示
- 可重放与可比较：必须保存每轮状态快照，支持回放和分支对比

## 4. 系统总体架构

系统采用六层架构。

### 4.1 交互展示层

职责：

- 提供项目创建、材料上传、模拟配置、结果查看入口
- 展示知识图谱、角色关系、时间线和世界分支
- 提供干预实验和重新推演操作

建议技术栈：

- Next.js
- Tailwind CSS
- Cytoscape.js
- ECharts

### 4.2 API 与任务编排层

职责：

- 提供 REST API
- 调度解析、抽取、构图、初始化、模拟、报告任务
- 统一任务状态和错误处理

建议技术栈：

- FastAPI
- Celery
- Redis

### 4.3 世界模型层

职责：

- 定义统一领域对象
- 保存模拟前、中、后的结构化世界状态
- 为不同场景提供统一抽象

建议技术栈：

- PostgreSQL
- Neo4j

### 4.4 认知与抽取层

职责：

- 解析文档和材料
- 抽取实体、关系、事件、证据、时间线
- 构建初始图谱
- 为 Agent 初始化提供基础结构

建议技术栈：

- PyMuPDF
- unstructured
- spaCy
- OpenAI 兼容 LLM API

### 4.5 模拟引擎层

职责：

- 以轮次方式驱动世界演化
- 根据规则和 Agent 决策更新世界状态
- 生成事件日志和未来分支

建议技术栈：

- Python 自研 simulation core

### 4.6 报告与解释层

职责：

- 生成主路径摘要
- 输出因果链解释
- 输出可干预建议和不确定性说明

建议技术栈：

- OpenAI 兼容 LLM API

## 5. 技术选型

### 5.1 前端

- 框架：Next.js
- 样式：Tailwind CSS
- UI 组件：shadcn/ui
- 图谱可视化：Cytoscape.js
- 图表：ECharts

选型理由：

- Next.js 便于快速出路演页面和后续产品化
- Cytoscape.js 比 D3 更适合复杂关系图
- Tailwind CSS 与 shadcn/ui 便于快速搭建统一视觉风格

### 5.2 后端

- API：FastAPI
- 异步任务：Celery
- 缓存与消息队列：Redis

选型理由：

- FastAPI 更适合结构化接口、Pydantic 模型和自动文档
- Celery 适合处理长任务，例如抽取、模拟、报告生成

### 5.3 数据层

- 业务数据库：PostgreSQL
- 图数据库：Neo4j
- 缓存：Redis
- 文件存储：本地文件系统，后续可替换为 MinIO

选型理由：

- PostgreSQL 负责项目、文档、任务、状态快照、报告等结构化数据
- Neo4j 负责人物、组织、证据、事件之间的关系分析和路径查找

### 5.4 AI 与抽取层

- 文档解析：PyMuPDF、unstructured
- NLP 抽取：spaCy
- LLM：OpenAI 兼容接口

选型理由：

- 文档解析和结构化抽取是第一版核心入口
- 采用兼容 OpenAI 协议的方式，便于切换模型供应商

## 6. 场景抽象模型

### 6.1 核心对象

系统统一抽象以下对象：

- Entity：实体，包含人、组织、地点、事件、物品、证据、资源
- Relationship：关系，包含社会关系、组织关系、因果关系、证据关系
- Agent：可行动角色，具备目标、偏好、记忆和行为能力
- WorldState：某一轮完整世界状态快照
- TimelineEvent：模拟中发生的事件
- HypothesisBranch：在关键节点产生的分支未来
- Intervention：用户注入的变量
- Constraint：规则与约束

### 6.2 Agent 结构

每个 Agent 至少包含：

- 基础身份信息
- 场景角色类型
- 目标集合
- 当前信念
- 已知信息范围
- 关系网络
- 行为风格
- 行动空间

示例：

```json
{
  "agent_id": "person_001",
  "role_type": "suspect",
  "goals": ["avoid_detection", "protect_secret"],
  "beliefs": ["investigator_is_close", "witness_knows_partial_truth"],
  "traits": ["defensive", "risk_taking"],
  "knowledge_scope": ["event_12", "evidence_03"],
  "relations": [
    {"target_id": "person_002", "type": "ally"},
    {"target_id": "person_005", "type": "conflict"}
  ],
  "action_space": ["speak", "hide", "move", "accuse", "collaborate"]
}
```

## 7. 核心流程设计

### 7.1 材料导入与解析流程

流程如下：

1. 用户创建项目
2. 用户上传 PDF、txt、markdown 或结构化材料
3. 系统解析文档内容并做基础清洗
4. 系统抽取实体、关系、事件、时间信息
5. 系统将抽取结果写入 PostgreSQL 和 Neo4j
6. 系统生成初始世界图谱

### 7.2 Agent 初始化流程

流程如下：

1. 从图谱中读取角色和关系
2. 基于场景模板生成角色目标和行为偏好
3. 使用 LLM 辅助补全动机、立场、知识边界
4. 构建标准化 Agent 配置
5. 保存 Agent 初始化结果

### 7.3 模拟流程

采用离散轮次、事件驱动模型。

每轮执行流程如下：

1. 读取当前 WorldState
2. 根据规则筛选当前可行动 Agent
3. 为每个 Agent 生成候选动作
4. 使用决策引擎对候选动作打分
5. 规则引擎筛除违规动作
6. 执行动作并生成事件
7. 更新世界状态
8. 记录 TimelineEvent
9. 判断是否需要产生新分支

### 7.4 报告生成流程

流程如下：

1. 读取主世界线和关键分支结果
2. 汇总关键事件、因果链和角色变化
3. 生成自然语言报告
4. 输出干预建议与风险说明

## 8. 模拟引擎设计

### 8.1 模块组成

模拟引擎由以下模块构成：

- SimulationOrchestrator：主调度器
- DecisionEngine：决策引擎
- RuleEngine：规则引擎
- EventEngine：事件引擎
- StateUpdater：状态更新器
- BranchEngine：分支生成器

### 8.2 设计说明

SimulationOrchestrator 控制每轮执行，DecisionEngine 根据 Agent 当前目标、信念、关系和环境生成候选动作，RuleEngine 检查场景约束，EventEngine 将动作转为事件，StateUpdater 更新世界状态，BranchEngine 在关键节点生成多未来分支。

### 8.3 核心接口示意

```python
class SimulationEngine:
    def run_step(self, world_state):
        candidate_actions = self.decision_engine.plan(world_state)
        valid_actions = self.rule_engine.filter(candidate_actions, world_state)
        events = self.event_engine.apply(valid_actions, world_state)
        next_state = self.state_updater.update(world_state, events)
        branches = self.branch_engine.evaluate(next_state, events)
        return next_state, events, branches
```

## 9. 规则系统设计

### 9.1 通用规则

- 时间规则：事件必须符合时间顺序
- 空间规则：角色行动必须符合位置约束
- 关系规则：对立、联盟、依赖关系影响行动概率
- 信息规则：角色只能基于已知信息决策
- 资源规则：资源有限会影响行为

### 9.2 场景规则

案件推理场景：

- 证据可能支持或冲突于某条叙述
- 嫌疑人可能试图隐藏、误导、联络同伴
- 调查者可收集、验证、比对信息

社会关系场景：

- 信息传播具有延迟和衰减
- 核心传播者对群体影响更大
- 阵营间关系会影响信息接收与立场变化

## 10. 数据存储设计

### 10.1 PostgreSQL 表建议

- projects
- documents
- extraction_tasks
- entities
- relationships
- agents
- simulation_runs
- world_states
- timeline_events
- hypothesis_branches
- interventions
- reports

### 10.2 Neo4j 图模型建议

节点类型：

- Person
- Organization
- Place
- Event
- Evidence
- Resource

边类型：

- KNOWS
- SUPPORTS
- OPPOSES
- PARTICIPATES_IN
- LOCATED_AT
- CAUSED_BY
- OWNS
- SUGGESTS
- CONFLICTS_WITH

### 10.3 WorldState 存储要求

每轮必须保存：

- 当前轮次
- 角色状态
- 关系变化
- 关键事件
- 外部变量
- 分支来源

保存快照是后续实现回放、比对、干预的前提。

## 11. API 设计草案

### 11.1 项目与材料

- `POST /projects`
- `GET /projects/{project_id}`
- `POST /projects/{project_id}/documents`
- `GET /projects/{project_id}/documents`

### 11.2 解析与构图

- `POST /projects/{project_id}/extract`
- `GET /projects/{project_id}/extract/{task_id}`
- `GET /projects/{project_id}/graph`

### 11.3 Agent 与模拟

- `POST /projects/{project_id}/agents/init`
- `GET /projects/{project_id}/agents`
- `POST /projects/{project_id}/simulate`
- `GET /projects/{project_id}/simulation/{run_id}`
- `GET /projects/{project_id}/timeline`

### 11.4 分支与报告

- `POST /projects/{project_id}/intervene`
- `POST /projects/{project_id}/branch`
- `GET /projects/{project_id}/branches`
- `GET /projects/{project_id}/report`

## 12. 前端页面设计

### 12.1 页面清单

- 首页
- 项目创建页
- 材料导入页
- 世界图谱页
- Agent 控制台
- 模拟运行页
- 结果报告页
- 分支对比页

### 12.2 路演关键展示组件

- 世界图谱
- 时间线回放
- 角色状态卡
- 主世界线与备选世界线
- 因果解释面板
- 干预实验面板

## 13. 目录结构建议

```text
silicon-sandbox/
├── apps/
│   └── api/
├── silicon-sandbox-ui/
├── packages/
│   ├── shared-schema/
│   ├── simulation-core/
│   ├── world-model/
│   ├── graph-service/
│   ├── parser-service/
│   └── llm-service/
├── infra/
│   ├── docker/
│   └── scripts/
├── data/
│   ├── uploads/
│   ├── projects/
│   └── demos/
└── docs/
```

## 14. MVP 实施范围

### 14.1 第一阶段包含

- 项目创建
- 材料上传
- 文档解析
- 实体关系抽取
- 图谱构建
- Agent 初始化
- 多轮模拟
- 结果报告
- 干预实验

### 14.2 第一阶段不包含

- 实时多人协作
- 实时联网抓取外部数据
- 强化学习
- 三维可视化沙盘
- 超长时记忆体系

## 15. 开发计划建议

### 第 1 周

- 完成技术脚手架搭建
- 接通项目创建、上传、任务查询
- 完成基础前端框架和视觉风格

### 第 2 周

- 完成文档解析与结构化抽取
- 打通 PostgreSQL 与 Neo4j
- 完成图谱展示

### 第 3 周

- 完成 Agent 初始化
- 实现第一版模拟主循环
- 输出时间线和状态快照

### 第 4 周

- 完成报告生成
- 完成干预实验
- 打磨路演页面和两套示例数据

## 16. 风险与应对

### 16.1 LLM 输出不稳定

应对：

- 所有关键输出强制结构化 JSON
- 抽取结果增加校验和归一化步骤
- 状态演化不直接依赖自然语言结果

### 16.2 场景跨度过大

应对：

- 第一阶段只做案件推理和社会推演
- 采用统一世界模型加场景插件方式

### 16.3 路演效果不足

应对：

- 保证图谱、时间线、分支可视化优先落地
- 提前准备固定高质量 demo 数据

## 17. 第二阶段扩展方向

- 接入赛事预测插件
- 引入概率图模型与因果推断
- 增加更强的规则编辑器
- 增加多用户协作和专家模式
- 接入外部实时数据源
- 增加评估体系和模拟对照实验

## 18. 结论

本方案优先满足快速落地、路演展示和后续自研演进三大目标。其核心不是做一个完全依赖 LLM 的“剧情生成器”，而是构建一个围绕世界状态、规则系统和多角色交互的模拟底座。案件推理和社会关系推演可以作为第一阶段双 Demo，以统一世界模型为核心，为后续扩展到赛事预测和更复杂的社会沙盘打下基础。
