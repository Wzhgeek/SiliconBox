# 迭代 01 测试计划

## 自动化

### 后端

```bash
cd apps/api
.venv/bin/python -m pytest tests/test_api_security.py tests/test_trust_service.py tests/test_api_trust.py -q
.venv/bin/python -m pytest tests -q
```

- 认证：健康检查匿名 200；无配置 503；错误/缺失 key 401；X-API-Key 与 Bearer 成功；query key 不接受；常量时间比较；`/foo/healthz` 等后缀不可绕过；测试环境显式旁路；安全头包含在成功与错误响应。
- Trust：配置指纹稳定、空配置不崩溃；排序稳定；模型调用聚合；引用映射只认真实事件；缺口与三层状态（完整/部分/不足）；项目/运行不匹配 404。

### 前端

```bash
cd apps/web
npm run build
npx eslint src/pages/LandingPage.tsx src/pages/ProjectsPage.tsx src/components/layout/AppLayout.tsx src/components/project/TrustTab.tsx src/pages/ProjectDetailPage.tsx
```

- 构建必须零错误；新组件无未处理 loading/error/empty 状态；所有原导航与项目操作仍存在。
- 键盘可操作性、焦点可见、对比度、窄屏布局人工代码审查。

## 手工验收（本地，不触生产）

1. 以 `APP_ENV=local` 且不设 `APP_API_KEY` 启动，匿名请求 `/api/v1/projects` = 503，`/api/v1/health` 可访问。
2. 设置测试密钥后，无头=401、带 `X-API-Key`=正常；`?api_key=` 不生效。
3. 启动 `apps/web`，检查 `/`、`/projects` 的桌面与窄屏页面；创建/删除/搜索/空状态。
4. 在已有运行的项目打开“可信度”，切换运行，确认检查清单、缺口、哈希、模型调用、引用列表均来自 API；无运行时显示解释性空状态。
5. 无 JS 控制台错误、无横向滚动破坏、深浅模式可读。

## 完成定义（DoD）

- 三项范围均有实现与验证；没有把未测试/未部署说成已完成；
- 无 P0/P1 未处理评审缺陷；
- 变更提交在 `feat/trust-first-iteration`，工作区仅保留用户原有未跟踪规划文件；
- 最终报告明确说明本地完成项、需要配置的运维步骤、未在生产部署。
