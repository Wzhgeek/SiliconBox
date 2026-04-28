import { Card, CardContent, CardHeader, CardTitle, EmptyState, IconSymbol } from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";

export default function LogsPage() {
  return (
    <>
      <PlaceholderAppBar title="Observability" />
      <div className="p-margin space-y-margin">
        <header>
          <h1 className="font-h1 text-h1 text-on-surface tracking-tight">可观测性</h1>
          <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
            LLM 调用日志 / 仿真各阶段指标 / 场景配置错误。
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
              icon="monitoring"
              title="可观测性面板规划中"
              description="自动 4 秒刷新 / localStorage 增量合并 / 按 info|warn|error 过滤 / fallback_used → warn。"
            />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
