import { Suspense, lazy } from "react";
import { BarChart3, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn, formatDate } from "@/lib/utils";
import { MarkdownFallback, getReportSourceMeta, safeJson } from "./utils";
import type { ReportItem, LLMMode } from "@/lib/api";
import { MODE_OPTIONS, REPORT_TYPE_OPTIONS } from "./constants";

const ChatMarkdown = lazy(() => import("@/components/ChatMarkdown"));

interface ReportsTabProps {
  reports: ReportItem[];
  selectedReportId: string | null;
  selectedReport: ReportItem | null;
  reportType: "simple" | "detailed";
  reportMode: LLMMode;
  chatMode: LLMMode;
  chatMessage: string;
  chatLoading: boolean;
  chatHistory: Array<{ id: string; role: "user" | "assistant"; content: string; ts: number }>;
  chatCitations: Array<Record<string, unknown>>;
  onSetSelectedReportId: (v: string | null) => void;
  onSetReportType: (v: "simple" | "detailed") => void;
  onSetReportMode: (v: LLMMode) => void;
  onSetChatMode: (v: LLMMode) => void;
  onSetChatMessage: (v: string) => void;
  onSetChatCitations: (v: Array<Record<string, unknown>>) => void;
  onSetChatHistory: (v: Array<{ id: string; role: "user" | "assistant"; content: string; ts: number }>) => void;
  onSetChatAnswer: (v: string | null) => void;
  onDownloadReport: (rid: string, format?: string) => Promise<void>;
  onSendReportChat: () => Promise<void>;
  onCreateReport: () => Promise<void>;
}

export function ReportsTab({
  reports, selectedReportId, selectedReport, reportType, reportMode, chatMode,
  chatMessage, chatLoading, chatHistory, chatCitations,
  onSetSelectedReportId, onSetReportType, onSetReportMode, onSetChatMode,
  onSetChatMessage, onSetChatCitations, onSetChatHistory, onSetChatAnswer,
  onDownloadReport, onSendReportChat, onCreateReport,
}: ReportsTabProps) {
  return (
    <>
      <div className="flex items-center justify-between gap-3 mb-4">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-emerald-500" />报告
          </h2>
          <div className="text-xs text-muted-foreground">
            可选简版或详版。简版使用单次 LLM 生成，详版会按 section 分段生成并控制每段长度。
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" onClick={() => void onCreateReport()} className="h-8 bg-emerald-600 text-white hover:bg-emerald-500">
            <BarChart3 className="w-3.5 h-3.5 mr-1.5" />
            生成报告
          </Button>
          <div className="w-28">
            <Select value={reportType} onValueChange={(v) => onSetReportType(v as "simple" | "detailed")}>
              <SelectTrigger className="h-8 text-xs"><SelectValue /></SelectTrigger>
              <SelectContent>
                {REPORT_TYPE_OPTIONS.map((opt) => (<SelectItem key={opt.value} value={opt.value}>{opt.label}</SelectItem>))}
              </SelectContent>
            </Select>
          </div>
          <div className="w-32">
            <Select value={reportMode} onValueChange={(v) => onSetReportMode(v as LLMMode)}>
              <SelectTrigger className="h-8 text-xs"><SelectValue /></SelectTrigger>
              <SelectContent>
                {MODE_OPTIONS.map((opt) => (<SelectItem key={opt.value} value={opt.value}>{opt.label}</SelectItem>))}
              </SelectContent>
            </Select>
          </div>
          <Badge variant="secondary" className="text-[10px]">{reports.length} 条</Badge>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(320px,420px)_minmax(0,1fr)] gap-6">
        <div className="min-w-0 h-[720px] overflow-hidden rounded-xl border border-border bg-card">
          <div className="px-4 py-3 border-b border-border flex items-center justify-between gap-3">
            <div className="text-sm font-semibold">报告列表</div>
            <div className="text-[11px] text-muted-foreground">{selectedReportId ? "已选择" : "请选择一份报告"}</div>
          </div>
          <div className="h-full grid grid-rows-[260px_minmax(0,1fr)] min-h-0">
            <div className="min-h-0 overflow-hidden border-b border-border">
              <ScrollArea className="h-full pr-2">
                <div className="p-3 space-y-2">
                  {reports.map((r) => {
                    const active = selectedReportId === r.id;
                    return (
                      <button key={r.id} onClick={() => { onSetSelectedReportId(r.id); onSetChatAnswer(null); onSetChatCitations([]); onSetChatHistory([]); }}
                        className={cn("w-full text-left rounded-lg border px-3 py-2 transition-colors", active ? "border-emerald-500/40 bg-emerald-500/5" : "border-border hover:bg-secondary")}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="text-xs font-medium truncate">{r.title || r.report_type}</div>
                            <div className="text-[10px] text-muted-foreground mt-0.5 flex flex-wrap items-center gap-1.5">
                              <span>{formatDate(r.created_at)}</span><span>·</span>
                              <span>{r.report_type === "simple" ? "简版" : "详版"}</span><span>·</span>
                              <span>{getReportSourceMeta(r).label}</span>
                            </div>
                          </div>
                          <div className="flex flex-col items-end gap-1 shrink-0">
                            <Badge variant={r.status === "completed" ? "default" : "secondary"} className="text-[10px] shrink-0">{r.status}</Badge>
                            <Badge variant="outline" className={cn("text-[10px] shrink-0", getReportSourceMeta(r).className)}>{getReportSourceMeta(r).short}</Badge>
                          </div>
                        </div>
                      </button>
                    );
                  })}
                  {reports.length === 0 && <div className="text-xs text-muted-foreground text-center py-10">暂无报告</div>}
                </div>
              </ScrollArea>
            </div>

            <div className="min-h-0 overflow-hidden flex flex-col">
              <div className="shrink-0 px-4 py-3 border-b border-border flex items-center justify-between gap-2">
                <div className="text-sm font-semibold">内容预览</div>
                {selectedReportId && (
                  <div className="flex items-center gap-2">
                    <Button size="sm" variant="outline" onClick={() => onDownloadReport(selectedReportId, "md")}>下载 md</Button>
                    <Button size="sm" variant="outline" onClick={() => onDownloadReport(selectedReportId, "json")}>下载 json</Button>
                    <Button size="sm" variant="outline" onClick={() => onDownloadReport(selectedReportId, "pdf")}>下载 pdf</Button>
                  </div>
                )}
              </div>
              <ScrollArea className="h-full min-h-0 flex-1 pr-2">
                <div className="p-4">
                  {!selectedReportId ? (
                    <div className="text-xs text-muted-foreground">选择左侧报告后，这里显示报告内容。</div>
                  ) : (
                    <div className="space-y-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <div className="text-sm font-semibold">{selectedReport?.title || selectedReport?.report_type || "报告"}</div>
                        <Badge variant="outline" className={cn("text-[10px]", getReportSourceMeta(selectedReport).className)}>{getReportSourceMeta(selectedReport).label}</Badge>
                        <Badge variant="secondary" className="text-[10px]">{selectedReport?.report_type === "simple" ? "简版" : "详版"}</Badge>
                        <Badge variant="secondary" className="text-[10px]">模式 {reportMode}</Badge>
                      </div>
                      <div className="rounded-lg border border-border/80 bg-muted/30 px-3 py-2 text-[11px] text-muted-foreground leading-relaxed">
                        {REPORT_TYPE_OPTIONS.find((opt) => opt.value === selectedReport?.report_type)?.hint} {getReportSourceMeta(selectedReport).description}
                      </div>
                      <div className="rounded-lg border border-border bg-background p-3 text-foreground/90">
                        {selectedReport?.markdown_content ? (
                          <Suspense fallback={<MarkdownFallback className="text-xs" />}>
                            <ChatMarkdown className="text-xs" text={selectedReport.markdown_content.slice(0, 4000)} />
                          </Suspense>
                        ) : (
                          <div className="text-xs text-muted-foreground">（该报告暂无 md 内容，可下载 json 查看完整结构）</div>
                        )}
                      </div>
                      <div className="text-[11px] text-muted-foreground">预览仅展示前 4000 字符。</div>
                    </div>
                  )}
                </div>
              </ScrollArea>
            </div>
          </div>
        </div>

        <div className="min-w-0 h-[720px] overflow-hidden rounded-xl border border-border bg-card flex flex-col">
          <div className="px-4 py-3 border-b border-border flex items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="text-sm font-semibold">报告问答</div>
              <div className="text-[11px] text-muted-foreground truncate">
                {selectedReportId ? `基于：${reports.find((x) => x.id === selectedReportId)?.title || reports.find((x) => x.id === selectedReportId)?.report_type || selectedReportId}` : "请选择左侧报告开始对话"}
              </div>
            </div>
            {selectedReportId && (
              <div className="flex items-center gap-2">
                <div className="w-28">
                  <Select value={chatMode} onValueChange={(v) => onSetChatMode(v as LLMMode)}>
                    <SelectTrigger className="h-8 text-xs"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      {MODE_OPTIONS.map((opt) => (<SelectItem key={opt.value} value={opt.value}>{opt.label}</SelectItem>))}
                    </SelectContent>
                  </Select>
                </div>
                <Button size="sm" variant="outline" onClick={() => { onSetChatHistory([]); onSetChatAnswer(null); onSetChatCitations([]); }}>清空对话</Button>
              </div>
            )}
          </div>

          <div className="flex-1 overflow-hidden">
            <ScrollArea className="h-full pr-2">
              <div className="p-4 space-y-3">
                {chatHistory.length === 0 ? (
                  <div className="text-xs text-muted-foreground py-10 text-center">
                    {selectedReportId ? "输入问题开始对话（支持回车发送，Shift+Enter 换行）" : "先在左侧选择一份报告"}
                  </div>
                ) : (
                  <>
                    {chatHistory.map((m) => (
                      <div key={m.id} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
                        <div className={cn("max-w-[85%] rounded-2xl px-3 py-2 leading-relaxed", m.role === "user"
                          ? "bg-emerald-600 text-white text-sm" : "bg-secondary text-foreground border border-border/60"
                        )}>
                          {m.role === "user" ? (
                            <div className="whitespace-pre-wrap text-sm">{m.content}</div>
                          ) : !m.content && chatLoading ? (
                            <div className="text-xs text-muted-foreground flex items-center gap-2">
                              <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />正在流式输出…
                            </div>
                          ) : (
                            <Suspense fallback={<MarkdownFallback />}><ChatMarkdown text={m.content} /></Suspense>
                          )}
                        </div>
                      </div>
                    ))}
                    {chatCitations.length > 0 && (
                      <details className="mt-2">
                        <summary className="text-xs text-muted-foreground cursor-pointer">引用来源（{chatCitations.length}）</summary>
                        <pre className="mt-2 text-[11px] text-muted-foreground whitespace-pre-wrap font-mono max-h-64 overflow-y-auto">{safeJson(chatCitations)}</pre>
                      </details>
                    )}
                  </>
                )}
              </div>
            </ScrollArea>
          </div>

          <div className="p-4 border-t border-border">
            <div className="flex items-end gap-2">
              <textarea
                className="flex-1 min-h-[44px] max-h-[160px] resize-none rounded-xl border border-border bg-background px-3 py-2 text-sm text-foreground outline-none focus:ring-2 focus:ring-emerald-500/40 disabled:opacity-60"
                value={chatMessage} onChange={(e) => onSetChatMessage(e.target.value)}
                placeholder={selectedReportId ? "输入问题…" : "请选择报告后输入…"}
                disabled={chatLoading || !selectedReportId}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void onSendReportChat(); } }}
              />
              <Button className="h-[44px] rounded-xl" onClick={onSendReportChat} disabled={chatLoading || !selectedReportId || !chatMessage.trim()}>
                {chatLoading ? "发送中..." : "发送"}
              </Button>
            </div>
            <div className="mt-2 text-[11px] text-muted-foreground flex items-center justify-between gap-2">
              <span>Enter 发送，Shift+Enter 换行</span>
              {selectedReportId && <span className="font-mono">chat mode: {chatMode}</span>}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
