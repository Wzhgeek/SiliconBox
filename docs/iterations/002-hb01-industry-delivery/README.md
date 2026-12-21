# 002 · HB-01 工业保供推演（可运行迭代）

> 目标仓库：`SiliconBox-51020`，分支：`codex/hubei-51020`。本轮只实现计划中的 HB-01 主线，不把它包装成通用工业求解器。

## 这次落地了什么

HB-01 是“车载显示模组缺料保交付”约束推演：在黄石供方延期 48 小时的情境下，比较 A 基线、B 跨仓加急、C 本地调拨三条路线的 **可交付量、缺口、增量费用、可行性、预算含义**，再把负责人的选择变成可追踪行动和报告。所有数字来自冻结输入与确定性规则；LLM 只在可选的复核路径中写“岗位视角的问题草稿”，不能改推荐、可行性或分配。

### Stage 0 · 工程止血

- 将主应用使用的 `simulation` job 类型与数据库约束、worker 注册表对齐（`industry_delivery` 场景类型也登记进场景目录）。
- 更正默认 JWT 密钥语义；`APP_ENV=local` 不再静默接受公开的默认密钥。
- 保证 `Base.metadata` 覆盖全部表模型，并让 Alembic autogenerate 能发现新表。

### Stage 1 · 规则推演内核

- 纯计算模块：`apps/api/app/simulation/industry/delivery.py`。
- 输入校验：订单数量/优先级、可用量、每套耗用、产能、增量预算、B/C 报价互斥与边界。
- 交付公式：
  - 可用板 = 登记总量 − 其中冻结量；初始净可交付为基线成品与可用资源的最小约束。
  - HB-01 默认输入：成品 360 套；登记驱动板 600 片，其中 120 片冻结；确定增量 120 片；每套用 1 片；新增产出上限 840 套。
  - A = 960 套（缺口 240）；B = 1200 套（成本 ¥19,200）；C = 1140 套（缺口 60，成本 ¥9,000）。
  - E05“加急车次减半”后 B 的增补量从 240 降到 120：A=960、B=1080、C=1140，此时 200 万分的预算下推荐 C。撤销/回到 S0 得到原 B 结论，历史结果不被覆盖。
  - 预算按“先最小缺口、再最小增量费用”排序，预算内最优和预算外可见要分开；不可行选项仍显示但禁止确认。
- 代码入口：`apps/api/app/simulation/industry/allocation.py` 的 `allocate_by_priority(...)`；`delivery.py` 的 `validate_scenario(...)`、`compute_comparison(...)`。规则版本 `RULES_VERSION="rules-hb01-v1"`。

### Stage 2 · 从材料到冻结证据

- 新增 13 张 `industry_*` 表与 Alembic 迁移 `47b5ff4f7600_add_industry_workflow_records.py`，覆盖草稿、快照、来源、状态、比较、决策、行动、复核、报告、结果/偏差、审计与幂等回放。
- 草稿：`POST /api/v1/projects/{project_id}/industry/drafts`。可传 `template_code="HB-01"`；或传 `document_ids` 从上传材料识别五类输入并更新来源引文与 `field_state`。
- 冻结前必须通过规则校验；未确认的 `assumed`/`uncertain` 或未解决的冲突会被拒绝，需在草稿中显式写入 `assumptions`。冻结会固定场景、源文件和字段状态。
- 上传映射只做确定性识别，支持演示包里的订单 CSV、库存 CSV、产能 Markdown、报价 CSV、演练脚本 Markdown，不把未知文件伪装成有效证据。重复批号在字段状态里记为已解决冲突，不计入二次库存。
- 五份合成演示材料在 [`demo/`](./demo/)，不包含真实客户或供应商数据。

### Stage 3 · 可解释比较与岗位复核

- 每次比较都从冻结快照和“当前状态”重新计算；事件注入后生成新状态 S1，不改原 S0 结果。同一幂等键重试会返回同一比较，不同请求体复用同一键返回 409。
- 返回值包含：输入依据/假设、A/B/C 选项的 `delivery`、`gap`、`cost_fen`、`eligible`、每笔订单分配与低优先级缺口、推荐码、状态标签、规则版本和嵌套计算依据。
- 规则复核 `POST .../comparisons/{id}/review` 生成四个岗位（计划/采购/质量/交付）的“立场、要问什么、依据来源”。`mode="ai"` 在项目或全局模型已配置时会让现有路由器写草拟建议，任何失败/无配置均回退规则复核，`mode` 与实际 `provider_called` 会如实记录。
- 模型被传入的只是该岗位可见的来源摘录与已注册计算值，返回的 `role_id` 和 `source_ids` 会再校验；它只产生附注型 `ai_draft`，不写规则结果，不伪造真人审批，不自动执行采购。
- 报告：`POST .../decisions/{id}/reports` 冻结已选路线与实际比较值，可下载 Markdown/PDF；报告会注明“不是采购单”，后续改比较不会改写旧报告。

### Stage 4 · 决策、行动与结果核对

- `POST .../decisions`（请求体含 `comparison_id`）须先明确 `option_code` 和 `reason` 才产生决策；不可行选项返回 422 `option_ineligible`；决策用 `Idempotency-Key` 做只回放一次的写保护。
- 决策生成可更新行动项（`owner/status/evidence/due_label`，状态流 `pending → in_progress/done/blocked`，`done` 后不可重开）。`PATCH .../actions/{action_id}` 的审计留痕与状态迁移一起保存。
- `POST .../decisions/{id}/outcomes` 登记多轮实际交付/费用，保存历史；`GET .../decisions/{decision_id}/outcomes` 展示每轮登记、预测 vs 实际和偏差。
- `GET .../overview` 汇总当前草稿、快照、比较、决策、行动、报告与审计；`GET .../drafts/{id}` 等详情接口始终带 `project_id` 范围检查，跨项目 ID 返回 404。
- 新增前端工作台：`apps/web/src/pages/IndustryProjectsPage.tsx`、`IndustryWorkbenchPage.tsx` 与 `apps/web/src/lib/industry-api.ts`，入口在 `App.tsx` / `AppLayout.tsx` 的项目侧栏与项目详情页。

## 运行

### 后端

```bash
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

需要本地 PostgreSQL 和现有的 project/document 基础表。测试用到的主要环境：`APP_ENV=test`、现有测试认证开关、数据库连接与项目模型；不要把测试密钥写进仓库。

### 前端

```bash
cd apps/web
npm install
npm run dev
```

生产构建：`npm run build`。入口页面新增“工业推演”项目视角和 `/industry` 工作台；选择或创建一个 `industrial_delivery` 项目后，从“新建草稿”选择 HB-01 模板，或上传 [`demo/`](./demo/) 的五份文件导入。

PDF 导出使用 `requirements.txt` 中的 ReportLab；它还需要 Pillow 才能导入成功。PDF 依赖未安装或渲染失败时，下载接口返回明确的 503 错误，不返回伪 PDF；Markdown 报告始终可下载。

### 手工验收 HB-01

1. 新建工业推演项目 `HB-01 验收`（场景类型 `industrial_delivery`）。
2. 新建草稿，`template_code=HB-01`。如需上传材料，上传 `demo/` 五份文件后带 `document_ids` 重建草稿；字段状态应显示五类均 verified，来源可追溯到 `01`–`05` 文件。
3. 若改用假设型草稿，补上 `assumptions` 明确标明“合成演练”；`freeze` 成功后锁定快照。
4. 预算 `2,000,000`（分）、事件为空：推荐 B；显示 A=960、B=1200、C=1140。
5. 预算 `2,000,000`、`event_ids=["E05"]`：状态 S1，推荐 C；A=960、B=1080、C=1140。
6. 预算 `890,000`：A=960 推荐；B/C 可见但不可行，尝试确认 B/C 应被拒。
7. 以 `mode=rules` 复核；如未配置模型，`mode=ai` 也应回退为 `rules` 且 `usage.provider_called=false`，不要显示虚假的 AI 结论。
8. 在可行业务草稿中确认 C、更新行动项、登记实际交付、生成并下载报告；再用同一 `Idempotency-Key` 重放决策，应得到同一 ID，不出现第二组行动项。

## 测试

在仓库根目录（示例路径按本机实际虚拟环境替换）：

```bash
APP_ENV=test PYTHONPATH=apps/api python -m pytest -q \
  apps/api/tests/test_industry_delivery.py \
  apps/api/tests/test_industry_stage0.py \
  apps/api/tests/test_api_route_coverage.py

# 真实本地 PostgreSQL 才跑：使用随机项目代码，结束时只删本项目与测试子记录
SILICONBOX_RUN_DB_TESTS=1 APP_ENV=test PYTHONPATH=apps/api python -m pytest -q \
  apps/api/tests/test_industry_api_workflow.py
```

本轮在本机实际结果：后端 46 项测试通过（规则 32、阶段 0 归因 3、报告渲染 4、接口路由覆盖 5、真实 PostgreSQL 工作流 2）。前端 `npm run build` 与相关文件 ESLint 通过。

浏览器验收（本地 API + PostgreSQL + Vite，合成数据）已走通：上传五份材料重建草稿 → 补假设并冻结 → S0 推荐 B（960/1200/1140）→ E05 生成 S1 推荐 C → 撤销事件回到 S0 → 四岗位规则复核 → 采纳 B 并填写理由 → 行动项依赖校验和状态更新 → 登记两批实际结果并保留偏差 → 生成只读报告并下载 Markdown 与 PDF。报告 PDF 在依赖可用时可下载中文正文；依赖缺失或渲染异常时只显示可读的 503 原因，不再把服务端异常栈暴露给浏览器。

## 当前边界（诚实版）

- **只实例化了一个行业案例**：模板目录有 HB-01 到 HB-04，但本轮可冻结/可计算的规则只有 HB-01；其他模板仅作为未来场景入口，不能宣称已经能做通用工业仿真。
- **规则引擎是确定性的线性分配**：不是随机仿真、系统动力学、强化学习或供应链优化求解器。价格只取上传/模板整数元口径，没有税、汇率、多币种、运力非线性或外部真实交期。
- **岗位视图不是 RBAC**：当前是来源/节点的视图裁剪与提示词边界，认证仍是应用级共享鉴权；正式生产要接组织、项目成员、审批与密钥管理。
- **AI 是辅助草稿，不是自主代理**：自动模型调用需要现有路由配置，未配置/失败会回退规则复核；没有模型自动改数字、自动下单或跳过人工确认的能力。尚未接生产级调用限额、prompt-injection 红队和多模态材料审阅。
- **导入是五类材料的确定性语义适配**，不是万能文档解析；任意 PDF/OCR/Email/Excel 需要下一轮抽取与人工确认流程。
- **报告是只读快照**，Markdown/PDF 导出基于已保存内容；不是法律或采购承诺。没接 ERP/MES/WMS、OTA、真实供应商、运输和财务系统。
- **未做大规模后台异步作业**：本轮是 request/response 规则计算与同步落库；原仓库的通用任务系统没有被改造成工业调度器。
