# 002 · HB-01 工业保供推演 — 从证据图谱到行动闭环

> 目标仓库：`SiliconBox-51020`，分支：`codex/hubei-51020`。本轮把 `plan/industry-51020` 的 HB-01 方案落成可运行的前后端工作台，并把证据、比较、复核、采纳、行动与复盘放进同一条可回看的记录。

## 这次落地了什么

HB-01 的场景是“车载显示模组缺料保交付”：黄石供方延期 48 小时，襄阳与十堰两笔订单须在 D3 18:00 前交付。工作台比较 A 维持原案、B 跨仓加急、C 本地调拨三条路线的 **到期可交量、缺口、增量费用、可行性与预算含义**，再把负责人的选择变成行动清单和复盘报告。

### Stage 0 · 工程底座

- 对齐 `simulation` job 类型与数据库约束，并把 `industry_delivery` 注册进场景目录。
- `APP_ENV=local` 不再静默接受公开的默认 JWT 密钥。
- 保证 `Base.metadata` 覆盖全部表模型，Alembic autogenerate 可发现新增表。

### Stage 1 · 规则推演内核

- 纯计算模块：`apps/api/app/simulation/industry/delivery.py`、`allocation.py`。
- 输入校验覆盖订单数量/优先级、可用量、每套耗用、产能、增量预算、B/C 报价互斥与边界。
- HB-01 默认输入：成品 360 套；登记驱动板 600 片，其中 120 片冻结；确定增量 120 片；每套用 1 片；新增产出上限 840 套。
- 结果：A = 960 套（缺口 240）；B = 1200 套（成本 ¥19,200）；C = 1140 套（缺口 60，成本 ¥9,000）。
- E05“加急车次减半”生效后，B 的增补量从 240 降至 120：A=960、B=1080、C=1140，预算 ¥20,000 时推荐 C；回到 S0 得到原 B 结论，历史比较保留。
- 排序规则：先最小缺口，再最小增量费用；预算内推荐与预算外选项分开显示，不可行方案保留为压力对照。
- 规则入口：`validate_scenario(...)`、`compute_comparison(...)`、`allocate_by_priority(...)`；规则版本 `delivery-rules-v1`。

### Stage 2 · 从材料到冻结证据

- 13 张 `industry_*` 表与迁移 `47b5ff4f7600_add_industry_workflow_records.py`，覆盖草稿、快照、来源、状态、比较、选项、决策、行动、复核、报告、结果/偏差、审计与幂等回放。
- `POST /api/v1/projects/{project_id}/industry/drafts`：传 `template_code="HB-01"` 创建草稿，或传 `document_ids` 从上传材料识别五类输入并更新引文与 `field_state`。
- 冻结前校验五类字段与冲突；`assumed`/`uncertain` 字段需在草稿中写入 `assumptions`。冻结会固定场景、来源与字段状态。
- 上传映射支持订单 CSV、库存 CSV、产能 Markdown、报价 CSV、事件脚本 Markdown；重复批号在字段状态里记为已解决冲突并只计一次。
- 五份演示材料在 [`demo/`](./demo/)，字段与图谱来源引用 E01–E05。

### Stage 3 · 可解释比较与岗位复核

- 每次比较从冻结快照与当前状态（S0/S1）重新计算；事件注入生成新状态，不改写旧状态的结果；幂等重试返回同一比较，冲突请求返回 409。
- 比较结果包含输入依据、假设、A/B/C 的 `delivery`、`gap`、`cost_fen`、`eligible`、逐单分配与缺口、推荐码、规则版本与嵌套计算依据。
- `POST .../comparisons/{id}/review`：规则模式生成计划、采购、质量、交付四个岗位的立场、问题、意见与来源；`mode="ai"` 使用项目或全局路由配置生成草拟岗位意见，失败时回退规则意见，`provider_called` 与 `mode` 如实记录。
- 模型只看到该岗位可见的来源摘录与已注册计算值；返回的 `role_id`、`source_ids` 会再次校验，AI 内容进入 `ai_draft` 附注层。
- `POST .../decisions/{id}/reports` 生成不可变决策报告，支持 Markdown 与 PDF 下载。

### Stage 4 · 决策、行动与结果核对

- `POST .../decisions` 记录 `option_code`、`reason` 与 `comparison_id`；不可行选项返回 422 `option_ineligible`；`Idempotency-Key` 支持写请求重放。
- 决策生成行动项，支持 `owner/status/evidence/due_label` 更新；状态流为 `pending → in_progress/done/blocked`，`done` 后不可重开；`PATCH .../actions/{action_id}` 与审计一起保存。
- `POST .../decisions/{id}/outcomes` 登记多轮实际交付与成本，`GET` 返回逐单预测、实际与偏差。
- 总览接口 `GET .../overview` 汇总草稿、快照、比较、决策、行动、报告与审计；所有详情接口执行 `project_id` 范围检查，跨项目 ID 返回 404。

### Stage 5 · 证据图谱与前端升级

- HB-01 证据图谱落库：5 份原始材料（E01–E05）、28 个实体、55 条关系；覆盖供方、延期事件、订单、客户、库存、报价、方案、约束、交付与证据。
- `POST /api/v1/projects/{project_id}/industry/hb01/graph` 幂等生成图谱；`GET /api/v1/projects/{project_id}/graph` 返回图谱。点选节点可查看事实字段、证据编号与流入/流出关系；支持只看业务节点、同步图谱数据。
- 工作台将图谱放在顶部主叙事区，并以证据覆盖卡展示每份材料的引用数；图谱边标签在默认视图下收敛，悬停详情由右侧面板承接，避免与节点信息重复。
- 左侧导航调整为三个分组、七个真实入口：工作区（项目总览、工业推演、场景库）、决策资产（报告中心、图谱洞察）、管理（模型路由、运行日志）。新增独立报告中心与图谱洞察页。
- 视觉对齐方案：`#F2F5F9` 后景、`#0C223E` 深蓝画布、`#2255DF` 主操作、`#A5460D` 警示，统一 `BrandMark`/`DecisionInstrument` 品牌、页面标题与导航语言。
- 演示文案改为明确的业务表达：场景模板、工作台状态、报告与行动指引采用正向描述；冻结假设、规则复核意见、报告与历史数据同步清理。当前 HB-01 项目数据扫描未发现遗留的否定式免责声明。

## 运行

### 后端

```bash
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

需要本地 PostgreSQL 与现有 `project`/`document` 基础表。测试环境使用 `APP_ENV=test` 与现有测试认证开关；数据库连接与测试密钥通过本地环境提供，不写入仓库。

### 前端

```bash
cd apps/web
npm install
npm run dev
```

生产构建：`npm run build`。入口：项目总览 `/projects`、场景库 `/scenarios`、报告中心 `/reports`、图谱洞察 `/graph`；从“工业推演”选择或创建 `industrial_delivery` 项目，进入 `/projects/{project_id}/industry` 工作台，可从 HB-01 模板创建草稿或上传 `demo/` 五份材料导入。

PDF 导出使用 `requirements.txt` 中的 ReportLab + Pillow；依赖可用时下载中文正文 PDF，渲染失败返回可读的 503 原因；Markdown 始终可下载。

## 手工验收 HB-01

1. 准备一个工业推演项目（`scenario_type="industrial_delivery"`），进入工业推演工作台。
2. 新建草稿 `template_code=HB-01`，或上传 `demo/` 五份材料后带 `document_ids` 重建草稿；五类字段应显示 `verified`，来源对应 E01–E05。
3. 冻结草稿为 V1，确认 S0 推荐 B：A=960、B=1200、C=1140；预算 ¥20,000。
4. 注入 E05 生成 S1：A=960、B=1080、C=1140，推荐 C；清空事件回到 S0，历史比较仍保留。
5. 切到预算 ¥8,900 验证边界：A 推荐，B/C 保留但不可采纳；尝试确认 B/C 返回 422。
6. 发起规则复核，查看四岗位意见；若已配置模型，可切到 AI 模式查看 `ai_draft` 与 `provider_called`。
7. 采纳一个可行方案，填写理由，更新行动项与依赖；登记实际交付和成本，核对偏差。
8. 生成报告并预览 Markdown，下载 Markdown/PDF；刷新页面后检查报告、审计和决策记录仍可回看。
9. 在图谱区点击任意节点，检查节点事实、证据编号和关系列表；同步图谱后可重复查看。
10. 浏览全部演示页，确认界面使用正向业务文案，且视觉风格与导航一致。

## 测试

在仓库根目录（虚拟环境路径按本机实际替换）：

```bash
APP_ENV=test PYTHONPATH=apps/api python -m pytest -q \
  apps/api/tests/test_industry_delivery.py \
  apps/api/tests/test_industry_report.py \
  apps/api/tests/test_industry_stage0.py \
  apps/api/tests/test_industry_graph_demo.py \
  apps/api/tests/test_api_trust.py \
  apps/api/tests/test_trust_service.py \
  apps/api/tests/test_api_route_coverage.py

# 真实本地 PostgreSQL 才跑；使用随机项目代码，结束时只删除本项目及测试子记录
SILICONBOX_RUN_DB_TESTS=1 APP_ENV=test PYTHONPATH=apps/api python -m pytest -q \
  apps/api/tests/test_industry_api_workflow.py
```

本轮本机实测：**117 项单元/路由/服务测试通过**，**2 项真实 PostgreSQL 工作流测试通过**；前端 `npm run build`、相关文件 ESLint 与 `git diff --check` 通过。

浏览器验收（本地 API + PostgreSQL + Vite）已走通：HB-01 图谱加载 28 实体 / 55 关系与 5 份来源；节点点击显示事实和证据；报告/行动/审计可回看；全部演示路由无控制台错误，演示正文字段中未发现遗留的免责声明词。此前完成的全流程也已验证：五份材料重建草稿 → 补假设并冻结 → S0/S1 比较 → 规则复核 → 采纳 B → 行动依赖与状态 → 两批实际结果 → Markdown/PDF 报告。

## 当前重点与下一步

- **HB-01 主线可运行**：HB-01 到 HB-04 模板同为场景入口，当前规则求解覆盖 HB-01；后续可把批次、替代料、运力曲线和多阶段库存策略加入规则库。
- **确定性与可解释性**：当前引擎执行可复算的线性分配；下一步可以加入随机仿真/约束规划对照层，并保留每次推荐的可追溯版本。
- **岗位视图与 AI 复核**：当前按来源和岗位裁剪模型可见上下文；下一步接入组织/项目成员/RBAC、审批流和模型调用限额。
- **图谱与材料**：当前支持五类材料的确定性导入；后续扩展 PDF/OCR/Email/Excel 抽取、人工复核队列和证据版本对比。
- **系统集成**：报告是只读快照，行动项可追踪；后续接入 ERP/MES/WMS、采购与运输系统，实现从演练到执行的受控同步。
- **异步作业**：当前重计算为同步请求；后续可把大批量比较与报告放入通用任务系统。
