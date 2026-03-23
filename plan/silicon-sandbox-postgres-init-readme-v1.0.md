# Silicon Sandbox PostgreSQL 初始化说明 v1.0

SQL 文件：

- [silicon-sandbox-postgres-init-v1.0.sql](/Volumes/WorkFile/AIDriver/plan/silicon-sandbox-postgres-init-v1.0.sql)

---

## 1. 这份 SQL 做了什么

这份初始化脚本已经创建了第一阶段 MVP 所需的核心表：

- `projects`
- `documents`
- `jobs`
- `entities`
- `relationships`
- `agents`
- `simulation_runs`
- `world_states`
- `timeline_events`
- `hypothesis_branches`
- `interventions`
- `reports`
- `scenario_templates`

同时包含：

- `pgcrypto` 扩展
- `updated_at` 自动更新时间触发器
- 核心索引
- 基础枚举约束

---

## 2. 推荐执行顺序

1. 先确认 PostgreSQL 已安装并可连接
2. 创建业务数据库，例如 `silicon_sandbox`
3. 执行初始化 SQL
4. 插入一批 `scenario_templates` 种子数据
5. 再开始接 FastAPI 和 SQLAlchemy

---

## 3. 执行示例

如果本机已经有 `psql`，可以直接执行：

```bash
psql -U postgres -d silicon_sandbox -f plan/silicon-sandbox-postgres-init-v1.0.sql
```

如果你使用的是其他用户名或连接地址，替换成自己的连接参数即可。

---

## 4. 当前已收敛的设计

为了保证第一版能尽快启动，这份表设计做了几个收敛：

- 没有把所有场景差异拆成大量子表，而是用 `attrs_json` 和 `config_json`
- 没有引入复杂权限体系
- 没有引入多租户
- 没有引入全文检索和向量检索表
- 优先支撑两个 Demo 场景

---

## 5. 建议下一步

建议下一步直接补这三样：

1. `scenario_templates` 种子数据 SQL
2. FastAPI `models/schemas/routes`
3. Neo4j 初始化约束和同步脚本
