import { useParams } from "react-router-dom";
import { ProjectWorkspace } from "@/features/project";
import { EmptyState } from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";

/**
 * 项目详情页：把工作台逻辑全部委托给 ProjectWorkspace（含 useProjectWorkspace hook + 7 Tab）。
 */
export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  if (!id) {
    return (
      <>
        <PlaceholderAppBar title="Project" />
        <div className="p-margin">
          <EmptyState icon="error" title="无效的项目 ID" />
        </div>
      </>
    );
  }
  return <ProjectWorkspace projectId={id} />;
}
