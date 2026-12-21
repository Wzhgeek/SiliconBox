# Agent 团队与协作约定

## 团队

| 角色 | 责任 | 交付 |
|---|---|---|
| Lead / 产品与架构 | 冻结范围、接口契约、任务拆分、最终集成与提交 | PRD、架构、最终报告 |
| Security Engineer | 默认拒绝认证、安全头、测试与配置迁移 | 安全代码、测试、配置说明 |
| Trust Backend Engineer | 只读 Trust API、确定性聚合逻辑、测试 | schema/service/route/tests |
| Product Designer / Frontend Engineer | 统一生产前端的设计语言和核心页面 | 设计系统、外壳、落地页、项目页 |
| Trust Frontend Engineer | 项目详情“可信度”视图与 API 集成 | TrustTab、类型、接入 |
| QA & Code Review Agent | 在实现后独立检查回归、安全边界、可用性、可维护性 | 评审记录、缺陷单 |

## 工作协议

1. 先读 PRD/架构与本角色文件，不跨所有权修改；需要跨文件变更先回报 Lead。
2. 保持旧功能可用；不修改真实 `.env`，不向 Git 写入密钥。
3. 每个实现角色完成自测并汇报：改动文件、验证命令、剩余风险。
4. Lead 在各自提交结果上做集成构建/测试；QA 复核最终 diff；缺陷按严重级别修复后复验。
5. Git 使用逻辑提交，不 force push，不改写既有历史；只推本地分支，除非用户另行授权远程发布。
