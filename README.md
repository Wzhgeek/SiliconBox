# SiliconBox 硅基沙盒

面向高不确定性决策的**证据驱动情景推演与演练工作台**。SiliconBox 把材料、角色、规则、多轮互动、推演分支和报告连成一条可以回看的证据链，帮助团队在危机沟通、谈判教学和战略规划中先比较不同选择，再回到原始记录核对依据。

它不是“预测未来”的水晶球，也不是通用多 Agent 聊天平台。模型生成的内容是推演素材，不应被当作已经核实的事实；详见[升级方案](plan/siliconbox-upgrade-strategy-2026-12.md)。

## 当前主线

本仓库正在以「可信优先」升级第一轮。唯一持续演进的工作台是 [`apps/web`](apps/web/)，[`silicon-sandbox-ui`](silicon-sandbox-ui/) 是历史版本，仅作对照保留。

- **项目与材料**：创建项目、导入材料、管理场景输入。
- **图谱与时间线**：从材料抽取实体、关系、事件与时间线。
- **角色与仿真**：生成角色、配置场景、多轮推演并查看分支、历史和演化过程。
- **报告与问答**：生成报告，围绕报告继续追问并导出。
- **证据可信视图（第一轮）**：在项目详情中查看记录完整性、时间线哈希、文件哈希、模型调用、报告引用与未知项；它只检查系统内可核对的记录，不能替代对原文或外部事实的核验。

## 仓库结构

- [`apps/api`](apps/api/)：FastAPI 主服务、业务编排与数据模型。
- [`apps/web`](apps/web/)：React 工作台（当前主线，使用 `/api/v1`）。
- [`sql`](sql/)：数据库初始化脚本。
- [`plan`](plan/)：升级方案与设计文档。
- [`docs/iterations/001-trust-first`](docs/iterations/001-trust-first/)：第一轮范围、契约、任务与验证记录。
- [`docs/iterations/003-showcase-catalog`](docs/iterations/003-showcase-catalog/)：12 个跨行业图谱案例的数据说明与重建方式。

### 跨行业图谱案例

项目库内置 12 个由简到繁的合成图谱案例（8–520 个节点、10–920 条关系），覆盖城市零售、医疗应急、港航物流、半导体供应链等 12 个领域。运行 `cd apps/api && PYTHONPATH=. python scripts/seed_showcase_projects.py` 可幂等生成；案例集中在「项目总览」与「图谱洞察」中浏览，不会混入「工业推演」项目入口。

## 快速开始

### 一键本地启动

```bash
cp .env.example .env
# 在 .env 中配置 LLM；APP_API_KEY 留空时，start-dev.sh 会为本次会话生成临时密钥
./start-dev.sh
```

脚本会启动 Docker 数据库、预置内置场景、启动 API 与 `apps/web`。默认：

- API：`http://127.0.0.1:8000`
- 前端：`http://localhost:3001`

脚本优先复用 shell 或根目录 `.env` 中的 `APP_API_KEY`，并将同一值注入前端构建环境；它不会把自动生成的密钥写入 `.env`。

### 手动启动

1. 配置 `.env`：至少填写数据库连接、LLM 配置与随机生成的 `APP_API_KEY`。
2. 启动数据库：`docker compose up -d`。
3. 启动后端：

   ```bash
   cd apps/api
   pip install -r requirements.txt
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

4. 启动前端：

   ```bash
   cd apps/web
   npm install
   VITE_API_KEY=<与 APP_API_KEY 相同的值> npm run dev
   ```

手动启动前端时请设置 `VITE_API_KEY`；只启动后端时，请用 `X-API-Key` 或 `Authorization: Bearer` 调用受保护接口。

### 鉴权边界

除精确的 `GET/HEAD /api/v1/health` 与 CORS 预检外，API 默认拒绝匿名访问（包括 `/docs` 与 `/openapi.json`）：

- 未配置 `APP_API_KEY` 时返回 `503 AUTH_NOT_CONFIGURED`，不会放行。
- 缺少或错误的密钥返回 `401`；仅接受 `X-API-Key` 或 Bearer 头，查询参数不受理。
- `APP_ENV=test` 仅为测试用途；不要用于部署。

## 验证

```bash
# API
cd apps/api
.venv/bin/python -m pytest tests -q

# Web
cd apps/web
npm run build
npm run lint
```

## 相关文档

- [`apps/web/README.md`](apps/web/README.md)：前端结构、开发约定、质量关卡。
- [`apps/api/README.md`](apps/api/README.md)：后端环境、模型路由、接口与运维。
- [`plan/siliconbox-upgrade-strategy-2026-12.md`](plan/siliconbox-upgrade-strategy-2026-12.md)：全面升级与场景拓展方案。

## 发布提醒

仓库尚无明确许可证。在公开协作、商业分发或发布之前，需要先决定许可证。部署与线上差异核对见升级方案；本仓库不包含生产环境密钥或备份数据。
