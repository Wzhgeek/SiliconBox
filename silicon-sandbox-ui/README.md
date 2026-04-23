# Silicon Sandbox UI

![Silicon Sandbox 品牌标识](src/assets/logo/SS_logo_text.png)

**Silicon Sandbox** 的官方工作台前端：与仓库根目录 [**`AIDriver` / 总说明**](../README.md) 中的后端 **`apps/api`** 联调，提供项目、材料、**流式图谱抽取**、时间线、**角色管理**、仿真与报告等能力。

---

## 技术栈

| 技术 | 用途 |
|------|------|
| React 19 + TypeScript | UI 与类型安全 |
| Vite 8 | 开发与构建 |
| Tailwind CSS 3.4 | 样式 |
| Radix UI + shadcn/ui | 可访问组件与布局 |
| React Router 7 | 路由 |
| Cytoscape | 图谱可视化 |

---

## 环境要求

- **Node.js** 20+
- **pnpm**（推荐）

---

## 快速开始

### 1. 启动后端

请先按 [**仓库根目录 README**](../README.md) 启动 PostgreSQL / Neo4j 与 API（默认 **http://127.0.0.1:8000**）。

### 2. 安装依赖并运行前端

```bash
cd silicon-sandbox-ui
pnpm install
pnpm dev
```

- 开发地址：**http://localhost:3000**
- 默认 **`/api/v1` 请求** 由 Vite **代理** 到 `http://localhost:8000`，与同目录 [`vite.config.ts`](vite.config.ts) 一致，**一般无需** 设置 `VITE_API_BASE`。

### 3. 直连非本机 API（可选）

当不以 Vite 代理访问后端时（例如联调远程网关）：

```bash
VITE_API_BASE=https://your-api.example.com/api/v1 pnpm dev
```

逻辑见 [`src/lib/api.ts`](src/lib/api.ts) 中的 `API_BASE`。

---

## 常用脚本

| 命令 | 说明 |
|------|------|
| `pnpm dev` | 开发服务器（HMR） |
| `pnpm build` | `tsc -b` + 生产构建，输出 `dist/` |
| `pnpm preview` | 本地预览构建产物 |
| `pnpm lint` | ESLint |

---

## 功能与页面对应（摘要）

| 区域 | 说明 |
|------|------|
| **概览** | 统计卡片；**导入 / 上传 / 删除**材料；配置实体/关系上限；**开始 LLM 抽取** |
| **图谱** | 抽取开始后 **SSE 流式**更新预览；**LLM 初始化角色**（可设人数）；人物节点可提升为 Agent |
| **时间线** | 展示抽取得到的时间线事件 |
| **角色管理** | 逐 Agent 编辑提示词相关字段、目标、信念、特质、行动空间与 `persona_json`，保存调用 `PATCH .../agents/{id}` |
| **模拟 / 历史 / 演化 / 报告** | 仿真 run、回放与报告（依赖后端与前置数据） |

更完整的端到端流程见 [**根目录 README**](../README.md) 中的「推荐业务工作流」一节。

---

## 与后端的约定

- REST 前缀：`/api/v1`（见 `src/lib/api.ts`）。
- **CORS**：后端 `.env` 中 `CORS_ALLOW_ORIGINS` 需包含 `http://localhost:3000`（及实际使用的 Origin）。
- **LLM 超时**：抽取 / 时间线 / 角色初始化耗时较长，后端需配置足够的 `LLM_EXTRACT_TIMEOUT_SECONDS` 等（见根目录 `.env.example`）。

---

## 生产部署提示

1. 执行 `pnpm build`，将 `dist/` 部署到静态资源服务（Nginx、对象存储 + CDN 等）。  
2. 由网关将浏览器访问路径 **`/api/v1`** **反向代理** 到真实 API，或构建时把 `VITE_API_BASE` 设为线上 API 根路径并重新 build。  
3. 勿将密钥写入前端仓库；仅使用可公开的 `VITE_*` 配置。

---

## 更多文档

- [**仓库总 README（启动、架构、产品说明）**](../README.md)  
- [**后端 `apps/api` 详述**](../apps/api/README.md)（多供应商 LLM、本地启动、业务接口）  
- [**OpenAPI 定义**](../api_doc/openapi.json)（`api_doc/openapi.json`）
