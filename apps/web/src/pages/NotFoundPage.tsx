import { Link } from "react-router-dom";
import { Button, EmptyState, IconSymbol } from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";

export default function NotFoundPage() {
  return (
    <>
      <PlaceholderAppBar title="404" />
      <div className="p-margin">
        <EmptyState
          icon="explore_off"
          title="页面未找到"
          description="路径不存在或已迁移。返回项目列表继续操作。"
          action={
            <Button asChild>
              <Link to="/projects">
                <IconSymbol name="arrow_back" size={16} />
                返回项目列表
              </Link>
            </Button>
          }
        />
      </div>
    </>
  );
}
