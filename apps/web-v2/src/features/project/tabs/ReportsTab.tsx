import { useState, useMemo } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  EmptyState,
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  Input,
  Label,
  Spinner,
  IconSymbol,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
  Markdown,
  useToast,
} from "@/components/ui";
import { reports as reportsApi, ApiError, type ReportItem, type LlmMode, type ReportType } from "@/api";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

/**
 * Reports Tab — Phase 4b：列表 + 创建 + 详情（含 markdown 渲染）+ 下载（md/pdf/json）。
 * 流式问答（chat/stream）留到 Phase 4c。
 */
export function ReportsTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { projectId, reports, isLoadingReports, runs, refreshReports } = ws;
  const { toast } = useToast();
  const [showCreate, setShowCreate] = useState(false);
  const [activeReport, setActiveReport] = useState<ReportItem | null>(null);

  if (isLoadingReports) {
    return (
      <Card>
        <CardContent>
          <Spinner label="加载报告列表…" />
        </CardContent>
      </Card>
    );
  }

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle>
            <IconSymbol name="description" size={20} className="text-primary" />
            报告 · {reports.length}
          </CardTitle>
          <div className="flex items-center gap-stack-sm">
            <Button
              variant="primary"
              size="sm"
              onClick={() => setShowCreate(true)}
              disabled={runs.length === 0}
              title={runs.length === 0 ? "请先完成至少一次仿真" : ""}
            >
              <IconSymbol name="add" size={14} />
              新建报告
            </Button>
            <Button variant="ghost" size="sm" onClick={() => refreshReports()}>
              <IconSymbol name="refresh" size={14} />
              刷新
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {reports.length === 0 ? (
            <EmptyState
              icon="description"
              title="尚无报告"
              description={
                runs.length === 0
                  ? "需要先在 Evolution Tab 跑至少一次仿真才能创建报告。"
                  : "点击右上角「新建报告」基于某次仿真生成 simple/detailed 报告。"
              }
            />
          ) : (
            <div className="space-y-stack-md">
              {reports.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => setActiveReport(r)}
                  className="w-full text-left flex items-center justify-between gap-stack-md
                    p-stack-md rounded border border-outline-variant/30 bg-surface-container/50
                    hover:bg-surface-container-high/60 hover:border-primary/40 transition-colors"
                >
                  <div className="flex flex-col gap-1 min-w-0">
                    <div className="font-h2 text-body-md text-on-surface truncate">{r.title}</div>
                    <div className="flex items-center gap-2 text-[11px] font-data-mono text-outline">
                      <Badge variant="outline">{r.report_type}</Badge>
                      {r.mode && <Badge variant="primary">{r.mode}</Badge>}
                      <span>{new Date(r.created_at).toLocaleString("zh-CN")}</span>
                      {r.run_id && <span>run {r.run_id.slice(0, 8)}…</span>}
                    </div>
                  </div>
                  <Badge
                    variant={
                      r.status === "completed" || r.status === "success"
                        ? "success"
                        : r.status === "failed"
                          ? "error"
                          : "outline"
                    }
                  >
                    {r.status}
                  </Badge>
                </button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <ReportCreateDialog
        open={showCreate}
        onOpenChange={setShowCreate}
        projectId={projectId}
        runs={runs}
        onCreated={() => {
          setShowCreate(false);
          refreshReports();
          toast({ title: "报告已创建", variant: "success" });
        }}
      />

      <ReportDetailDialog
        report={activeReport}
        projectId={projectId}
        onClose={() => setActiveReport(null)}
      />
    </>
  );
}

/* ============ ReportCreateDialog ============ */

function ReportCreateDialog({
  open,
  onOpenChange,
  projectId,
  runs,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  projectId: string;
  runs: UseProjectWorkspaceReturn["runs"];
  onCreated: () => void;
}) {
  const { toast } = useToast();
  const [runId, setRunId] = useState<string>(runs[0]?.id ?? "");
  const [title, setTitle] = useState<string>("");
  const [reportType, setReportType] = useState<ReportType>("detailed");
  const [mode, setMode] = useState<LlmMode>("balanced");

  const createMutation = useMutation({
    mutationFn: () =>
      reportsApi.createReport(projectId, {
        run_id: runId,
        title: title.trim() || undefined,
        report_type: reportType,
        mode,
      }),
    onSuccess: () => onCreated(),
    onError: (err) =>
      toast({
        title: "创建失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="add" size={18} className="mr-1.5 align-middle" />
            新建报告
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-stack-md">
          <div className="space-y-1">
            <Label>选择仿真 Run</Label>
            <Select value={runId} onValueChange={setRunId}>
              <SelectTrigger>
                <SelectValue placeholder="选择仿真" />
              </SelectTrigger>
              <SelectContent>
                {runs.map((r) => (
                  <SelectItem key={r.id} value={r.id}>
                    {r.run_name} <span className="text-outline ml-1">· {r.status}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>标题（可选）</Label>
            <Input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="不填则后端自动生成"
              maxLength={120}
            />
          </div>
          <div className="grid grid-cols-2 gap-stack-md">
            <div className="space-y-1">
              <Label>报告类型</Label>
              <Select value={reportType} onValueChange={(v) => setReportType(v as ReportType)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="simple">simple — 单次 LLM</SelectItem>
                  <SelectItem value="detailed">detailed — 分段生成</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label>LLM 模式</Label>
              <Select value={mode} onValueChange={(v) => setMode(v as LlmMode)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="fast">fast</SelectItem>
                  <SelectItem value="balanced">balanced</SelectItem>
                  <SelectItem value="deep">deep</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button
            onClick={() => createMutation.mutate()}
            disabled={!runId || createMutation.isPending}
          >
            {createMutation.isPending ? <Spinner /> : "创建"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ ReportDetailDialog ============ */

function ReportDetailDialog({
  report,
  projectId,
  onClose,
}: {
  report: ReportItem | null;
  projectId: string;
  onClose: () => void;
}) {
  const md = useMemo(() => {
    if (!report) return "";
    if (report.markdown_content) return report.markdown_content;
    // 优雅降级：从 report_json 提取
    if (report.report_json) {
      return "```json\n" + JSON.stringify(report.report_json, null, 2) + "\n```";
    }
    return "（报告内容为空）";
  }, [report]);

  return (
    <Dialog open={!!report} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-4xl max-h-[85vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="description" size={18} className="mr-1.5 align-middle" />
            {report?.title}
          </DialogTitle>
        </DialogHeader>
        {report && (
          <div className="space-y-stack-md">
            <div className="flex items-center gap-2 text-[11px] font-data-mono text-outline">
              <Badge variant="outline">{report.report_type}</Badge>
              {report.mode && <Badge variant="primary">{report.mode}</Badge>}
              <Badge
                variant={
                  report.status === "completed" || report.status === "success"
                    ? "success"
                    : report.status === "failed"
                      ? "error"
                      : "outline"
                }
              >
                {report.status}
              </Badge>
              <span>{new Date(report.created_at).toLocaleString("zh-CN")}</span>
            </div>
            <Markdown className="bg-surface-container-lowest/40 border border-outline-variant/30 rounded p-stack-md">
              {md}
            </Markdown>
            <div className="flex items-center gap-stack-sm pt-2 border-t border-outline-variant/30">
              <span className="font-label-caps text-[11px] text-outline">下载格式：</span>
              <Button
                size="sm"
                variant="ghost"
                onClick={() =>
                  reportsApi.downloadReport(projectId, report.id, "md", report.title)
                }
              >
                <IconSymbol name="download" size={14} />
                Markdown
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() =>
                  reportsApi.downloadReport(projectId, report.id, "pdf", report.title)
                }
              >
                <IconSymbol name="picture_as_pdf" size={14} />
                PDF
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() =>
                  reportsApi.downloadReport(projectId, report.id, "json", report.title)
                }
              >
                <IconSymbol name="data_object" size={14} />
                JSON
              </Button>
            </div>
            <div className="text-[11px] font-data-mono text-outline border-t border-outline-variant/30 pt-2">
              <IconSymbol name="schedule" size={14} className="align-middle mr-1" />
              报告问答（chat/stream）见 Phase 4c
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
