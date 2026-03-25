"use client";

import { useEffect, useState, useCallback } from "react";
import { FileText, Loader2, MessageSquare, Send, Download, Plus } from "lucide-react";
import { api, type ReportItem } from "@/lib/api";

interface Props {
  projectId: string;
  runId: string | null;
}

/** 对话消息 */
interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  citations?: Record<string, unknown>[];
}

export default function ReportView({ projectId, runId }: Props) {
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [selectedReport, setSelectedReport] = useState<ReportItem | null>(null);
  const [creating, setCreating] = useState(false);
  const [loading, setLoading] = useState(false);

  /* 对话状态 */
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);

  /** 加载报告列表 */
  const loadReports = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.listReports(projectId);
      setReports(list);
    } catch (err) {
      console.error("加载报告列表失败:", err);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => { loadReports(); }, [loadReports]);

  /** 创建报告 */
  const handleCreate = async () => {
    if (!runId) return;
    setCreating(true);
    try {
      const result = await api.createReport(projectId, { run_id: runId, report_type: "summary" });
      await loadReports();
      // 自动选中新报告
      const detail = await api.getReport(projectId, result.report_id);
      setSelectedReport(detail);
      setChatMessages([]);
    } catch (err) {
      alert("创建报告失败: " + String(err));
    } finally {
      setCreating(false);
    }
  };

  /** 选中报告 */
  const handleSelect = async (reportId: string) => {
    try {
      const detail = await api.getReport(projectId, reportId);
      setSelectedReport(detail);
      setChatMessages([]);
    } catch (err) {
      console.error("加载报告详情失败:", err);
    }
  };

  /** 发送对话 */
  const handleChat = async () => {
    if (!selectedReport || !chatInput.trim()) return;
    const userMsg = chatInput.trim();
    setChatInput("");
    setChatMessages((prev) => [...prev, { role: "user", content: userMsg }]);
    setChatLoading(true);
    try {
      const result = await api.chatReport(projectId, selectedReport.id, userMsg);
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: result.answer, citations: result.citations },
      ]);
    } catch (err) {
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: `对话失败: ${String(err)}` },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  /* ===== 未选中报告：列表视图 ===== */
  if (!selectedReport) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <FileText className="w-5 h-5 text-[var(--accent)]" />
            推演报告
          </h2>
          <button
            onClick={handleCreate}
            disabled={creating || !runId}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--accent)] text-white text-sm hover:bg-[var(--accent-hover)] disabled:opacity-50 transition-colors"
          >
            {creating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            生成报告
          </button>
        </div>

        {!runId && (
          <p className="text-sm text-[var(--text-muted)]">请先完成推演后再生成报告</p>
        )}

        {loading ? (
          <div className="flex justify-center py-8">
            <Loader2 className="w-6 h-6 animate-spin text-[var(--accent)]" />
          </div>
        ) : reports.length === 0 ? (
          <p className="text-sm text-[var(--text-muted)] text-center py-8">暂无报告</p>
        ) : (
          <div className="space-y-2">
            {reports.map((r) => (
              <button
                key={r.id}
                onClick={() => handleSelect(r.id)}
                className="w-full text-left rounded-lg border border-[var(--border)] bg-[var(--bg-card)] px-4 py-3 hover:bg-[var(--bg-hover)] transition-colors"
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium">{r.title}</span>
                  <span className="text-xs text-[var(--text-muted)]">
                    {new Date(r.created_at).toLocaleString("zh-CN")}
                  </span>
                </div>
                <div className="text-xs text-[var(--text-muted)] mt-1">
                  {r.report_type} · {r.status}
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }

  /* ===== 报告详情 + 对话 ===== */
  const reportJson = selectedReport.report_json || {};
  const execSummary = reportJson.executive_summary as Record<string, unknown> | undefined;
  const agentAnalysis = (reportJson.agent_analysis || []) as Record<string, unknown>[];
  const turningPoints = (reportJson.key_turning_points || []) as Record<string, unknown>[];

  return (
    <div className="space-y-4">
      {/* 顶部导航 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setSelectedReport(null)}
            className="text-xs px-2 py-1 rounded bg-[var(--bg-hover)] text-[var(--text-muted)] hover:text-[var(--text)]"
          >
            ← 返回列表
          </button>
          <h2 className="text-lg font-semibold">{selectedReport.title}</h2>
        </div>
        <a
          href={`/api/v1/projects/${projectId}/reports/${selectedReport.id}/download`}
          className="flex items-center gap-1 text-xs px-3 py-1.5 rounded-lg bg-[var(--bg-hover)] text-[var(--text-muted)] hover:text-[var(--text)]"
        >
          <Download className="w-3.5 h-3.5" /> 下载 Markdown
        </a>
      </div>

      {/* 执行摘要 */}
      {execSummary && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4">
          <h3 className="text-sm font-semibold mb-2">执行摘要</h3>
          <p className="text-sm text-[var(--text-muted)]">{String(execSummary.headline || "")}</p>
        </div>
      )}

      {/* 关键转折点 */}
      {turningPoints.length > 0 && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4">
          <h3 className="text-sm font-semibold mb-2">关键转折点</h3>
          <div className="space-y-1.5">
            {turningPoints.slice(0, 5).map((tp, i) => (
              <div key={i} className="text-xs text-[var(--text-muted)] flex items-start gap-2">
                <span className="shrink-0 px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300">
                  第{String(tp.round_no)}轮
                </span>
                <span>{String(tp.title)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Agent 分析 */}
      {agentAnalysis.length > 0 && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4">
          <h3 className="text-sm font-semibold mb-2">Agent 分析</h3>
          <div className="space-y-2">
            {agentAnalysis.map((a, i) => (
              <div key={i} className="text-xs">
                <span className="px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-300 mr-2">
                  {String(a.selected_action_type)}
                </span>
                <span className="text-[var(--text-muted)]">{String(a.summary)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 对话区域 */}
      <div className="rounded-xl border border-[var(--accent)]/30 bg-[var(--bg-card)] overflow-hidden">
        <div className="px-4 py-2 border-b border-[var(--border)] flex items-center gap-2">
          <MessageSquare className="w-4 h-4 text-[var(--accent)]" />
          <span className="text-sm font-medium">报告对话</span>
          <span className="text-xs text-[var(--text-muted)]">基于报告内容进行问答</span>
        </div>
        <div className="p-4 max-h-64 overflow-y-auto space-y-3">
          {chatMessages.length === 0 && (
            <p className="text-xs text-[var(--text-muted)] text-center py-4">
              试试问：&quot;哪一轮是关键转折？&quot; 或 &quot;各角色的决策逻辑是什么？&quot;
            </p>
          )}
          {chatMessages.map((msg, i) => (
            <div key={i} className={`text-sm ${msg.role === "user" ? "text-right" : ""}`}>
              <div className={`inline-block max-w-[80%] px-3 py-2 rounded-lg ${
                msg.role === "user"
                  ? "bg-[var(--accent)]/20 text-[var(--text)]"
                  : "bg-[var(--bg-hover)] text-[var(--text-muted)]"
              }`}>
                {msg.content}
              </div>
              {msg.citations && msg.citations.length > 0 && (
                <div className="text-xs text-[var(--text-muted)] mt-1">
                  引用：{msg.citations.map((c, j) => (
                    <span key={j} className="mr-2">第{String(c.round_no)}轮 {String(c.event_code)}</span>
                  ))}
                </div>
              )}
            </div>
          ))}
          {chatLoading && (
            <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
              <Loader2 className="w-3 h-3 animate-spin" /> 思考中...
            </div>
          )}
        </div>
        <div className="px-4 py-3 border-t border-[var(--border)] flex items-center gap-2">
          <input
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && handleChat()}
            placeholder="输入问题..."
            className="flex-1 px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm"
          />
          <button
            onClick={handleChat}
            disabled={chatLoading || !chatInput.trim()}
            className="p-2 rounded-lg bg-[var(--accent)] text-white disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
