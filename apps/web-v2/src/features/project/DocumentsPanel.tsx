import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Button,
  Badge,
  IconSymbol,
  EmptyState,
  Spinner,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  CodeBlock,
  useToast,
} from "@/components/ui";
import { projects, ApiError, type ID, type DocumentItem } from "@/api";
import { cn } from "@/lib/utils";

/**
 * 文档管理面板（材料导入 + 列表 + 删除 + 预览 + 触发下载 + import demo）。
 *
 * 业务不变量（notes 5.2 / 11.3）：
 *   - 上传走 FormData，不要手动 Content-Type
 *   - 仅 case_reasoning 场景能 import-demo（其他场景后端会 400）
 *   - 预览路径区分 txt/md/json/csv（PlainTextResponse） vs pdf/docx（FileResponse）
 *   - 上传/删除/导入完成后，需要刷新 dashboard、entities（防止已抽取数据与新材料不一致）
 */

const ALLOWED_TYPES = ["pdf", "docx", "txt", "md", "json", "csv"];
const ACCEPT = ALLOWED_TYPES.map((t) => `.${t}`).join(",");

const TEXT_TYPES = new Set(["txt", "md", "json", "csv"]);

export function DocumentsPanel({
  projectId,
  scenarioType,
  documents,
  isLoading,
}: {
  projectId: ID;
  scenarioType?: string;
  documents: DocumentItem[];
  isLoading: boolean;
}) {
  const qc = useQueryClient();
  const { toast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null);
  const [previewText, setPreviewText] = useState<string>("");
  const [previewLoading, setPreviewLoading] = useState(false);

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["projects", projectId, "documents"] });
    qc.invalidateQueries({ queryKey: ["projects", projectId, "detail"] });
    qc.invalidateQueries({ queryKey: ["projects", projectId, "dashboard"] });
  };

  const uploadMutation = useMutation({
    mutationFn: (file: File) => projects.uploadDocument(projectId, file),
    onSuccess: (resp) => {
      toast({
        title: "上传完成",
        description: `parse_status: ${resp.parse_status}`,
        variant: "success",
      });
      invalidate();
    },
    onError: (err) =>
      toast({
        title: "上传失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  const deleteMutation = useMutation({
    mutationFn: (docId: ID) => projects.deleteDocument(projectId, docId),
    onSuccess: () => {
      toast({ title: "已删除", variant: "success" });
      invalidate();
    },
    onError: (err) =>
      toast({
        title: "删除失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  const importDemoMutation = useMutation({
    mutationFn: () => projects.importDemo(projectId),
    onSuccess: () => {
      toast({ title: "已导入示例材料", variant: "success" });
      invalidate();
    },
    onError: (err) =>
      toast({
        title: "导入失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    uploadMutation.mutate(file);
    e.target.value = ""; // 允许重复上传同一文件
  };

  const openPreview = async (doc: DocumentItem) => {
    setPreviewDoc(doc);
    setPreviewText("");
    if (TEXT_TYPES.has(doc.file_type)) {
      setPreviewLoading(true);
      try {
        const text = await projects.previewDocumentText(projectId, doc.id);
        setPreviewText(text);
      } catch (err) {
        toast({
          title: "预览失败",
          description: err instanceof ApiError ? err.message : String(err),
          variant: "error",
        });
      } finally {
        setPreviewLoading(false);
      }
    }
  };

  const triggerDownload = (doc: DocumentItem) => {
    projects.downloadDocument(projectId, doc.id, doc.name).catch((err) => {
      toast({
        title: "下载失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      });
    });
  };

  const showDemoButton = scenarioType === "case_reasoning";

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <IconSymbol name="upload_file" size={20} className="text-primary" />
          材料管理 · {documents.length}
        </CardTitle>
        <div className="flex items-center gap-stack-sm">
          {showDemoButton && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => importDemoMutation.mutate()}
              disabled={importDemoMutation.isPending}
            >
              <IconSymbol name="auto_stories" size={14} />
              {importDemoMutation.isPending ? "导入中…" : "导入示例"}
            </Button>
          )}
          <input
            ref={fileInputRef}
            type="file"
            accept={ACCEPT}
            onChange={onFileChange}
            className="hidden"
          />
          <Button
            variant="primary"
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploadMutation.isPending}
          >
            <IconSymbol name="upload" size={14} />
            {uploadMutation.isPending ? "上传中…" : "上传文件"}
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <Spinner label="加载文档…" />
        ) : documents.length === 0 ? (
          <EmptyState
            icon="upload_file"
            title="尚未导入任何材料"
            description={`支持 ${ALLOWED_TYPES.join(" / ")}。${showDemoButton ? "或点击「导入示例」一键加载内置案例。" : ""}`}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-body-sm text-body-sm">
              <thead className="font-label-caps text-label-caps text-outline">
                <tr>
                  <th className="py-2 pr-3">名称</th>
                  <th className="py-2 pr-3">类型</th>
                  <th className="py-2 pr-3">状态</th>
                  <th className="py-2 pr-3">来源</th>
                  <th className="py-2 pr-3">更新</th>
                  <th className="py-2 pr-3 text-right">操作</th>
                </tr>
              </thead>
              <tbody>
                {documents.map((doc) => (
                  <tr
                    key={doc.id}
                    className="border-t border-outline-variant/30 hover:bg-surface-container-high/40"
                  >
                    <td className="py-2 pr-3 text-on-surface truncate max-w-[280px]">
                      {doc.name}
                    </td>
                    <td className="py-2 pr-3">
                      <Badge variant="outline">{doc.file_type}</Badge>
                    </td>
                    <td className="py-2 pr-3">
                      <Badge
                        variant={
                          doc.parse_status === "success"
                            ? "success"
                            : doc.parse_status === "failed"
                              ? "error"
                              : "warning"
                        }
                      >
                        {doc.parse_status}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 font-data-mono text-[11px] text-outline">
                      {doc.source_type}
                    </td>
                    <td className="py-2 pr-3 font-data-mono text-[11px] text-outline">
                      {new Date(doc.updated_at).toLocaleString("zh-CN")}
                    </td>
                    <td className="py-2 pr-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => openPreview(doc)}
                          title="预览"
                        >
                          <IconSymbol name="visibility" size={14} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => triggerDownload(doc)}
                          title="下载"
                        >
                          <IconSymbol name="download" size={14} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className={cn("text-error hover:bg-error-container/30")}
                          onClick={() => {
                            if (window.confirm(`确定删除文档「${doc.name}」？`)) {
                              deleteMutation.mutate(doc.id);
                            }
                          }}
                          disabled={deleteMutation.isPending}
                          title="删除"
                        >
                          <IconSymbol name="delete" size={14} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>

      {/* 预览对话框 */}
      <Dialog open={!!previewDoc} onOpenChange={(o) => !o && setPreviewDoc(null)}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              <IconSymbol name="description" size={18} className="mr-1.5 align-middle" />
              {previewDoc?.name}
            </DialogTitle>
          </DialogHeader>
          {previewDoc && TEXT_TYPES.has(previewDoc.file_type) ? (
            previewLoading ? (
              <Spinner label="加载预览…" />
            ) : (
              <CodeBlock language={previewDoc.file_type} className="max-h-[60vh]">
                {previewText}
              </CodeBlock>
            )
          ) : (
            <EmptyState
              icon="picture_as_pdf"
              title={`${previewDoc?.file_type.toUpperCase()} 暂不支持内联预览`}
              description="该格式走二进制下载链路，请使用「下载」按钮在本机打开。"
              action={
                previewDoc && (
                  <Button onClick={() => triggerDownload(previewDoc)}>
                    <IconSymbol name="download" size={14} />
                    下载文件
                  </Button>
                )
              }
            />
          )}
        </DialogContent>
      </Dialog>
    </Card>
  );
}
