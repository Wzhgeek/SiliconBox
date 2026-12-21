# 迭代 01 架构与接口契约

## 1. 关键决策

- **D-001：`apps/web` 是唯一生产前端。** 它包含落地页、错误边界和更完整的项目详情能力，且 `start-dev.sh` 已启动它。`silicon-sandbox-ui` 标记为历史归档，不继续镜像功能。
- **D-002：安全默认拒绝。** 只有精确的 `GET/HEAD /api/v1/health` 与 CORS 预检匿名放行。`APP_ENV=test` 是自动化测试专用显式旁路；其他环境缺少 `APP_API_KEY` 时返回 503，而不是放行。
- **D-003：只读 Trust API 从现有表计算。** 不新增数据库迁移，不回写模型生成结果。输出证据索引、完整性检查与缺口，不输出“可信分数”。
- **D-004：模块化单体优先。** 新能力作为独立 router/service/schema 和前端组件接入，避免继续膨胀 1450 行的 `projects.py`。

## 2. 认证请求处理

```
request
  ├─ OPTIONS / exact /api/v1/health → pass
  ├─ APP_ENV == "test" → pass（仅自动化测试）
  ├─ APP_API_KEY 未配置 → 503 AUTH_NOT_CONFIGURED
  ├─ X-API-Key 或 Authorization: Bearer 与密钥 hmac.compare_digest 不通过 → 401 UNAUTHORIZED
  └─ 通过 → route
```

- `api_key` 查询参数不再被读取，避免泄露到访问日志和浏览器历史。
- 401 响应带 `WWW-Authenticate: Bearer`。
- 所有响应带 `X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Permissions-Policy`。
- 前端使用 `VITE_API_KEY` 注入 `X-API-Key`；同源生产部署时由构建环境提供或使用同源会话网关。此迭代不实现浏览器登录态。

## 3. Trust API 契约

`GET /api/v1/projects/{project_id}/simulations/{run_id}/trust`

统一包在 `ApiResponse` 中；项目或运行不存在，或运行不属于该项目时返回 404。

```json
{
  "schema_version": "1.0",
  "generated_at": "2026-12-21T12:00:00Z",
  "project_id": "uuid",
  "run_id": "uuid",
  "run": {
    "run_name": "主世界线_v1",
    "status": "success",
    "scenario_type": "case_reasoning",
    "current_round": 2,
    "max_rounds": 2,
    "stop_reason": "completed",
    "scenario_id": "uuid|null",
    "scenario_version_no": 1,
    "parent_run_id": null,
    "based_on_branch_id": null
  },
  "reproducibility": {
    "config_fingerprint": "sha256(canonical config_json)",
    "scenario_snapshot_present": true,
    "world_states": [{"id": "uuid", "round_no": 1, "state_hash": "abc", "is_checkpoint": true}],
    "model_calls": {"total": 3, "succeeded": 3, "fallback_used": 0, "providers": ["x"], "models": ["y"], "total_tokens": 120},
    "input_document_count": 2
  },
  "reports": [{"id": "uuid", "title": "报告", "status": "complete", "report_type": "simple", "citation_count": 3, "event_citations_mapped": 2, "has_generation_metrics": true}],
  "branches": [{"id": "uuid", "branch_name": "分支", "probability_score": 0.55, "risk_score": 0.6, "has_evidence_reference": false}],
  "event_count": 5,
  "timeline_event_ids": ["uuid"],
  "checks": [{"code": "config_recorded", "label": "已登记推演配置", "status": "pass|warn|fail", "detail": "..."}],
  "gaps": [{"code": "missing_report", "severity": "warning", "title": "尚未生成报告", "detail": "..."}],
  "completeness": {"status": "traced|partial|insufficient", "passed": 4, "total": 6, "label": "4 / 6 项可核对"},
  "disclaimer": "仅反映已登记记录，不代表外部事实核验或结果正确性。"
}
```

### 计算规则（必须实现且可单测）

1. `config_fingerprint` 对 `config_json or {}` 使用 `json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)` 后 SHA-256。
2. `scenario_snapshot_present`：`config_json` 含非空 `scenario_snapshot_summary`。
3. `world_states` 按 `round_no, created_at` 稳定排序；检查只确认 `state_hash` 字段是否登记，不重算内容摘要，也不验证前后链接。因此界面和接口都不能把它称为已验证的哈希链。
4. `model_calls` 按 `run_id` 聚合 `LLMCallTrace`；`succeeded = status == "ok"`，`fallback_used` 计数 `fallback_used == True`，`providers/models` 去重排序，`total_tokens` 忽略空值求和。
5. `report.citation_count` 是 `report_json.citation_index` 列表长度；`event_citations_mapped` 是其中 `type in {"timeline_event","round_summary"}` 且具有 `event_code` 且命中本运行事件代码的引用数（仅 `timeline_event` 引用通常带 `event_code`；按实际字段计算，不夸大）。
6. `has_evidence_reference` 检查分支 `branch_summary` 的 `evidence`、`evidence_refs`、`citations`、`source_events` 中任一非空。否则在 UI 中只能称“模型估计，未附事件引用”。
7. 检查清单固定为：
   - `config_recorded`：`config_json` 非空；
   - `scenario_snapshot`：场景快照存在；
   - `state_recorded`：至少一个世界状态且全部状态有非空 `state_hash`（仅登记检查，不代表内容哈希已验证）；
   - `timeline`：至少一个事件；
   - `report_evidence`：至少一份报告且至少一条引用能映射到本运行事件；
   - `model_attribution`：至少一条模型调用记录且 provider/model 非空。
8. `completeness.status`：通过数 = total → `traced`；通过数 > 0 → `partial`；0 → `insufficient`。它只汇总登记检查，不叫“可信分”，也不证明事实正确或运行可完全复现。
9. 输入文档数是项目当前材料数，属于项目级上下文，不宣称是该次运行固定输入。

## 4. 前端结构

- 设计语言：暖白/墨黑高对比、翡翠绿作为唯一主强调色；衬线展示标题配无衬线正文；网格与细描边；避免常见紫色渐变 AI 模板。
- 应用外壳：桌面侧栏 + 移动端顶栏菜单；当前导航清晰；页面统一最大宽度与留白。
- 页面：`LandingPage` 重写，`ProjectsPage` 重写增强，`AppLayout` 重写，`index.css`/Tailwind 令牌升级。
- 项目详情保留全部旧标签，仅增加“可信度”；新增 `components/project/TrustTab.tsx` 与 API 类型，不修改推演逻辑。
- 新增路由 `*` 回到安全页面，避免未知地址空白。

## 5. 文件所有权（并行开发时避免冲突）

- 安全工程：`core/auth.py`, `core/config.py`, `core/security_headers.py`, `main.py`, `.env.example`, `tests/conftest.py`, `tests/test_api_security.py`
- Trust 后端：`app/schemas/trust.py`, `app/services/trust_service.py`, `app/api/routes/trust.py`, `app/api/router.py`, `tests/test_trust_service.py`, `tests/test_api_trust.py`
- 前端体验：`index.css`, `tailwind.config.js`, `App.tsx`, `layout/AppLayout.tsx`, `LandingPage.tsx`, `ProjectsPage.tsx`, 可选新 `components/brand/*`
- 前端可信度：`lib/api.ts`, `components/project/TrustTab.tsx`, `pages/ProjectDetailPage.tsx`
- 文档与集成：`docs/iterations/**`, `README.md`；由 Lead 最终整合。
