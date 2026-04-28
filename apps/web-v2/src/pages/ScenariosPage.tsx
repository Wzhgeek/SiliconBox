import { Card, CardContent, CardHeader, CardTitle, EmptyState, IconSymbol } from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";

export default function ScenariosPage() {
  return (
    <>
      <PlaceholderAppBar title="Scenarios" />
      <div className="p-margin space-y-margin">
        <header>
          <h1 className="font-h1 text-h1 text-on-surface tracking-tight">场景控制面</h1>
          <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
            场景定义 + 5 类子资源（角色 / 规则 / 互动 / 图谱策略 / 报告模板）+ validate/publish。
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
              icon="view_quilt"
              title="场景控制面规划中"
              description="覆盖 24 个后端端点；JSON 字段统一走 JsonEditor 解析校验（notes 11.11.2）。"
            />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
