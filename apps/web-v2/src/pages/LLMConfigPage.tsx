import { Card, CardContent, CardHeader, CardTitle, EmptyState, IconSymbol } from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";

export default function LLMConfigPage() {
  return (
    <>
      <PlaceholderAppBar title="LLM Config" />
      <div className="p-margin space-y-margin">
        <header>
          <h1 className="font-h1 text-h1 text-on-surface tracking-tight">LLM 路由控制面</h1>
          <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
            Provider × Model × Routing Policy × Candidate + discover/sync/test/resolve。
          </p>
        </header>
        <Card>
          <CardHeader>
            <CardTitle>
              <IconSymbol name="schedule" size={20} className="text-tertiary" />
              Phase 5 将上线
            </CardTitle>
          </CardHeader>
          <CardContent>
            <EmptyState
              icon="psychology"
              title="LLM 路由配置规划中"
              description="覆盖 18 个后端端点。新前端不再依赖 .env，直接在 UI 管理供应商、模型、路由策略与候选 fallback 链。"
            />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
