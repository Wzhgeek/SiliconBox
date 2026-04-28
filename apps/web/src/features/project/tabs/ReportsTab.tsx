import { useEffect, useMemo, useRef, useState } from "react";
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
  Textarea,
  Label,
  Spinner,
  IconSymbol,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
  Markdown,
  CodeBlock,
  useToast,
} from "@/components/ui";
import {
  reports as reportsApi,
  ApiError,
  type ReportItem,
  type LlmMode,
  type ReportType,
  type SseEvent,
} from "@/api";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";
import { cn } from "@/lib/utils";

/**
 * Reports Tab — Phase 4c：列表 + 创建 + 详情（含 markdown 渲染 + 三格式下载 + 流式问答）。
 *
 * 流式问答（notes 5.8 / 11.10.5 / 11.11.4）：
 *   - 推荐 chat/stream，事件 token / done / error
 *   - done 携带 citations + source_method
 *   - 阻塞式 chat 仅作降级备用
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

  // open 时如有空 runId 则自动选首个
  useEffect(() => {
    if (open && !runId && runs[0]) setRunId(runs[0].id);
  }, [open, runId, runs]);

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

/* ============ ReportDetailDialog（含流式问答） ============ */

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  /** done 事件携带 */
  citations?: Record<string, unknown>[];
  source_method?: string;
  /** 是否在流式接收中 */
  streaming?: boolean;
}

function ReportDetailDialog({
  report,
  projectId,
  onClose,
}: {
  report: ReportItem | null;
  projectId: string;
  onClose: () => void;
}) {
  const { toast } = useToast();
  const md = useMemo(() => {
    if (!report) return "";
    if (report.markdown_content) return report.markdown_content;
    if (report.report_json) {
      return "```json\n" + JSON.stringify(report.report_json, null, 2) + "\n```";
    }
    return "（报告内容为空）";
  }, [report]);

  /* ===== 问答状态 ===== */
  const [question, setQuestion] = useState("");
  const [chatMode, setChatMode] = useState<LlmMode>("balanced");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef<(() => void) | null>(null);
  const chatScrollRef = useRef<HTMLDivElement>(null);

  // 关闭对话框时停止流并清理
  useEffect(() => {
    if (!report) {
      if (abortRef.current) abortRef.current();
      abortRef.current = null;
      setMessages([]);
      setStreaming(false);
      setQuestion("");
    }
  }, [report]);

  // 自动滚到底
  useEffect(() => {
    chatScrollRef.current?.scrollTo({ top: chatScrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  function sendQuestion() {
    if (!report || !question.trim() || streaming) return;
    const userMsg: ChatMessage = { role: "user", content: question.trim() };
    const assistantMsg: ChatMessage = { role: "assistant", content: "", streaming: true };
    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setQuestion("");
    setStreaming(true);

    abortRef.current = reportsApi.chatReportStream(
      projectId,
      report.id,
      { message: userMsg.content, mode: chatMode },
      {
        onEvent: (e: SseEvent) => handleChatEvent(e),
        onError: (err) => {
          appendErrorToLastAssistant(err instanceof ApiError ? err.message : String(err));
          setStreaming(false);
          toast({
            title: "问答失败",
            description: err instanceof ApiError ? err.message : String(err),
            variant: "error",
          });
        },
        onEnd: () => {
          setStreaming(false);
          setMessages((prev) => {
            const next = [...prev];
            const last = next[next.length - 1];
            if (last && last.role === "assistant" && last.streaming) {
              next[next.length - 1] = { ...last, streaming: false };
            }
            return next;
          });
        },
      },
    );
  }

  function handleChatEvent(e: SseEvent) {
    const data = e.data as Record<string, unknown> | string;
    switch (e.event) {
      case "token": {
        const delta =
          typeof data === "string"
            ? data
            : typeof (data as Record<string, unknown>)?.delta === "string"
              ? ((data as Record<string, unknown>).delta as string)
              : typeof (data as Record<string, unknown>)?.text === "string"
                ? ((data as Record<string, unknown>).text as string)
                : "";
        if (!delta) return;
        setMessages((prev) => {
          const next = [...prev];
          const last = next[next.length - 1];
          if (last && last.role === "assistant") {
            next[next.length - 1] = { ...last, content: last.content + delta };
          }
          return next;
        });
        break;
      }
      case "done": {
        const obj = (typeof data === "object" && data) || {};
        setMessages((prev) => {
          const next = [...prev];
          const last = next[next.length - 1];
          if (last && last.role === "assistant") {
            next[next.length - 1] = {
              ...last,
              streaming: false,
              citations: (obj as Record<string, unknown>).citations as Record<string, unknown>[],
              source_method: (obj as Record<string, unknown>).source_method as string,
            };
          }
          return next;
        });
        break;
      }
      case "error": {
        const detail =
          typeof data === "object"
            ? (((data as Record<string, unknown>).message as string) ?? "问答出错")
            : String(data);
        appendErrorToLastAssistant(detail);
        setStreaming(false);
        break;
      }
    }
  }

  function appendErrorToLastAssistant(err: string) {
    setMessages((prev) => {
      const next = [...prev];
      const last = next[next.length - 1];
      if (last && last.role === "assistant") {
        next[next.length - 1] = {
          ...last,
          content: (last.content || "") + (last.content ? "\n\n" : "") + `**[错误]** ${err}`,
          streaming: false,
        };
      }
      return next;
    });
  }

  function abortChat() {
    if (abortRef.current) {
      abortRef.current();
      abortRef.current = null;
    }
    setStreaming(false);
  }

  return (
    <Dialog open={!!report} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-5xl max-h-[90vh] overflow-hidden flex flex-col p-0">
        <DialogHeader className="p-margin pb-stack-sm">
          <DialogTitle>
            <IconSymbol name="description" size={18} className="mr-1.5 align-middle" />
            {report?.title}
          </DialogTitle>
        </DialogHeader>
        {report && (
          <div className="flex-1 overflow-hidden grid grid-cols-1 lg:grid-cols-2 gap-0 px-margin pb-margin">
            {/* 左：报告正文 */}
            <div className="overflow-y-auto pr-stack-sm space-y-stack-md border-r border-outline-variant/20">
              <div className="flex items-center gap-2 text-[11px] font-data-mono text-outline flex-wrap">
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
              <Markdown className="bg-surface-container-lowest/40 border border-outline-variant/30 rounded p-stack-md max-h-[60vh] overflow-y-auto">
                {md}
              </Markdown>
              <div className="flex items-center gap-stack-sm pt-2 border-t border-outline-variant/30 flex-wrap">
                <span className="font-label-caps text-[11px] text-outline">下载：</span>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => reportsApi.downloadReport(projectId, report.id, "md", report.title)}
                >
                  <IconSymbol name="download" size={14} />
                  Markdown
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => reportsApi.downloadReport(projectId, report.id, "pdf", report.title)}
                >
                  <IconSymbol name="picture_as_pdf" size={14} />
                  PDF
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => reportsApi.downloadReport(projectId, report.id, "json", report.title)}
                >
                  <IconSymbol name="data_object" size={14} />
                  JSON
                </Button>
              </div>
            </div>

            {/* 右：报告问答 */}
            <div className="flex flex-col overflow-hidden pl-stack-md">
              <div className="flex items-center justify-between gap-2 mb-stack-sm">
                <div className="flex items-center gap-2">
                  <IconSymbol name="forum" size={16} className="text-secondary-fixed" />
                  <span className="font-h2 text-body-md text-on-surface">报告问答</span>
                  {streaming && (
                    <Badge variant="primary" className="animate-pulse">
                      流式中…
                    </Badge>
                  )}
                </div>
                <Select value={chatMode} onValueChange={(v) => setChatMode(v as LlmMode)}>
                  <SelectTrigger className="h-7 w-28">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="fast">fast</SelectItem>
                    <SelectItem value="balanced">balanced</SelectItem>
                    <SelectItem value="deep">deep</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              {/* 消息流 */}
              <div
                ref={chatScrollRef}
                className="flex-1 overflow-y-auto bg-surface-container-lowest/40 border border-outline-variant/30 rounded p-stack-sm space-y-stack-sm min-h-[300px] max-h-[55vh]"
              >
                {messages.length === 0 ? (
                  <p className="font-body-sm text-[12px] text-outline italic p-2">
                    在下方输入问题（基于本报告内容）。
                  </p>
                ) : (
                  messages.map((msg, idx) => (
                    <div
                      key={idx}
                      className={cn(
                        "rounded p-stack-sm",
                        msg.role === "user"
                          ? "bg-primary/10 border border-primary/20"
                          : "bg-surface-container/60 border border-outline-variant/30",
                      )}
                    >
                      <div className="flex items-center gap-1.5 mb-1">
                        <IconSymbol
                          name={msg.role === "user" ? "person" : "smart_toy"}
                          size={14}
                          className={msg.role === "user" ? "text-primary" : "text-secondary-fixed"}
                        />
                        <span className="font-label-caps text-[10px] uppercase tracking-widest text-outline">
                          {msg.role === "user" ? "You" : "Assistant"}
                        </span>
                        {msg.streaming && (
                          <span className="font-data-mono text-[10px] text-primary animate-pulse">●</span>
                        )}
                      </div>
                      <Markdown className="font-body-sm text-body-sm">
                        {msg.content || (msg.streaming ? "_…_" : "（无回答）")}
                      </Markdown>
                      {msg.source_method && (
                        <div className="mt-1 font-label-caps text-[10px] text-outline">
                          source: {msg.source_method}
                        </div>
                      )}
                      {msg.citations && msg.citations.length > 0 && (
                        <details className="mt-1">
                          <summary className="cursor-pointer font-label-caps text-[10px] text-tertiary">
                            {msg.citations.length} 条 citation
                          </summary>
                          <CodeBlock language="json" className="mt-1 text-[11px] max-h-40">
                            {JSON.stringify(msg.citations, null, 2)}
                          </CodeBlock>
                        </details>
                      )}
                    </div>
                  ))
                )}
              </div>

              {/* 输入框 */}
              <div className="mt-stack-sm flex gap-stack-sm">
                <Textarea
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                      e.preventDefault();
                      sendQuestion();
                    }
                  }}
                  rows={2}
                  placeholder="提一个关于本报告的问题…  Ctrl/⌘+Enter 发送"
                  disabled={streaming}
                  className="flex-1"
                />
                {streaming ? (
                  <Button variant="destructive" onClick={abortChat}>
                    <IconSymbol name="stop" size={14} />
                    中止
                  </Button>
                ) : (
                  <Button
                    variant="primary"
                    onClick={sendQuestion}
                    disabled={!question.trim()}
                  >
                    <IconSymbol name="send" size={14} />
                    发送
                  </Button>
                )}
              </div>
            </div>
          </div>
        )}
        <DialogFooter className="p-margin pt-stack-sm border-t border-outline-variant/20">
          <Button variant="ghost" onClick={onClose}>
            关闭
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
