import { Suspense, lazy } from "react";
import { cn, truncateText, truncateMiddle, formatDate, pct } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";

import type { AgentItem, GraphData, GraphNode, GraphEdge, ReportItem, SimulationDetailResponse } from "@/lib/api";
import type { EvolutionAgentBehavior, EvolutionEntry, JsonRecord } from "./constants";

const GraphView = lazy(() => import("@/components/GraphView"));
const ChatMarkdown = lazy(() => import("@/components/ChatMarkdown"));

/* ── Helper functions ── */

export function asRecord(value: unknown): JsonRecord | null {
  if (value == null || typeof value !== "object" || Array.isArray(value)) return null;
  return value as JsonRecord;
}

export function asRecordArray(value: unknown): JsonRecord[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => asRecord(item))
    .filter((item): item is JsonRecord => item != null);
}

export function getObjectArrayField(value: unknown, key: string): JsonRecord[] {
  const record = asRecord(value);
  return record ? asRecordArray(record[key]) : [];
}

export function getAgentishId(value: unknown): string | null {
  const record = asRecord(value);
  if (!record) return null;
  const raw = record.agent_id ?? record.id;
  return raw == null ? null : String(raw);
}

export function inferLastCompletedRoundNo(sim: SimulationDetailResponse): number {
  const fromRun = Number(sim.run.current_round) || 0;
  const fromStates = sim.states.length
    ? Math.max(0, ...sim.states.map((s) => Number(s.round_no) || 0))
    : 0;
  const fromEvents = sim.events.length
    ? Math.max(0, ...sim.events.map((e) => (e.round_no != null ? Number(e.round_no) || 0 : 0)))
    : 0;
  return Math.max(fromRun, fromStates, fromEvents, 0);
}

export function pickFirstText(obj: unknown, keys: string[]): string | null {
  const record = asRecord(obj);
  if (!record) return null;
  for (const k of keys) {
    const v = record[k];
    if (typeof v === "string" && v.trim()) return v.trim();
  }
  return null;
}

export function safeJson(val: unknown): string {
  try {
    if (typeof val === "string") return val;
    return JSON.stringify(val, null, 2);
  } catch {
    return String(val);
  }
}

/* ── Report helpers ── */

export function getReportSourceMethod(report: ReportItem | null | undefined): string {
  const content = report?.report_json ?? report?.content_json ?? {};
  const meta = report?.meta_json ?? {};
  const generationMetrics = asRecord(content.generation_metrics);
  const direct =
    (typeof content.report_source_method === "string" && content.report_source_method) ||
    (typeof meta.report_source_method === "string" && meta.report_source_method) ||
    (typeof generationMetrics?.source_method === "string" && generationMetrics.source_method) ||
    "";
  return String(direct || "").trim();
}

export function getReportSourceMeta(report: ReportItem | null | undefined) {
  const raw = getReportSourceMethod(report);
  if (raw.includes("real_llm")) {
    return {
      short: "真实 LLM",
      label: "真实 LLM 生成",
      description: "这份报告已命中真实模型生成摘要与结论，可直接作为交付物阅读。",
      className: "border-emerald-500/30 text-emerald-300",
    };
  }
  if (raw.includes("template") || raw.includes("fallback")) {
    return {
      short: "模板回退",
      label: "模板回退生成",
      description: "这份报告优先尝试 LLM，但本次因超时或失败回退到模板构建器；结构完整，但语言总结更保守。",
      className: "border-amber-500/30 text-amber-300",
    };
  }
  return {
    short: "未标注",
    label: "生成来源未标注",
    description: "当前报告没有写入明确的来源标记，可通过 observability 进一步核查实际模型调用情况。",
    className: "border-border text-muted-foreground",
  };
}

/* ── Edge/Graph display helpers ── */

export function buildEntityNameMap(entities: Array<{ id: string; name: string }>): Record<string, string> {
  const m: Record<string, string> = {};
  for (const e of entities) m[String(e.id)] = e.name;
  return m;
}

export function formatEdgeDisplay(edge: GraphEdge, labelMap: Record<string, string>) {
  const sourceLabel = truncateText(labelMap[String(edge.source)] || String(edge.source), 14);
  const targetLabel = truncateText(labelMap[String(edge.target)] || String(edge.target), 14);
  const edgeLabel = truncateText(edge.type, 16);
  return `${sourceLabel} → ${targetLabel} · ${edgeLabel}`;
}

/* ── Agent text builders ── */

export function buildDialogueText(transcript: unknown): string {
  if (!Array.isArray(transcript) || transcript.length === 0) return "无对话内容";
  const lines: string[] = [];
  for (const item of transcript.slice(0, 6)) {
    const record = asRecord(item);
    if (!record) {
      lines.push(String(item));
      continue;
    }
    const speaker = pickFirstText(record, ["speaker", "role", "from", "author", "name"]) ?? "agent";
    const msg = pickFirstText(record, ["message", "content", "text", "utterance", "msg"]) ?? safeJson(record);
    lines.push(`${speaker}: ${msg}`);
  }
  if (transcript.length > 6) lines.push(`...（省略 ${transcript.length - 6} 条）`);
  return lines.join("\n");
}

export function buildAgentRoundText(
  agentId: string,
  meta: AgentItem | undefined,
  agentState: unknown,
  cognitionLog: unknown,
): string {
  const role = meta?.role_type ?? "agent";
  const header = `角色：${role}\nAgentId：${agentId}`;
  const lines: string[] = [header];
  const agentStateRecord = asRecord(agentState);
  const cognitionLogRecord = asRecord(cognitionLog);

  if (agentStateRecord) {
    const selected = pickFirstText(agentStateRecord, ["selected_action", "selectedAction", "action", "final_action"]);
    const lastActions = Array.isArray(agentStateRecord.last_actions ?? agentStateRecord.lastActions)
      ? (agentStateRecord.last_actions ?? agentStateRecord.lastActions)
      : [];
    const pressure = agentStateRecord.pressure_level ?? agentStateRecord.pressureLevel;
    const knowledge = agentStateRecord.knowledge_score ?? agentStateRecord.knowledgeScore;

    lines.push("决策状态：");
    lines.push(`- selected_action: ${selected ?? "—"}`);
    if (Array.isArray(lastActions) && lastActions.length > 0) {
      lines.push(`- last_actions: ${lastActions.slice(0, 5).map(String).join(" | ")}${lastActions.length > 5 ? " | ..." : ""}`);
    } else {
      lines.push(`- last_actions: —`);
    }
    lines.push(`- pressure_level: ${pressure ?? "—"}`);
    lines.push(`- knowledge_score: ${knowledge ?? "—"}`);
  }

  if (cognitionLogRecord) {
    lines.push("");
    lines.push("认知与对话（文本化）：");
    const sessionKey = cognitionLogRecord.session_key ?? cognitionLogRecord.sessionKey ?? null;
    if (sessionKey) lines.push(`- session_key: ${String(sessionKey)}`);
    const observationSummary = cognitionLogRecord.observation_summary;
    const beliefUpdates = cognitionLogRecord.belief_updates;
    const finalDecision = cognitionLogRecord.final_decision;
    const reflectionNotes = cognitionLogRecord.reflection_notes;
    const dialogueTranscript = cognitionLogRecord.dialogue_transcript;
    const decisionText =
      pickFirstText(finalDecision, ["summary", "decision", "action", "selected_action", "content", "text", "message"]) ??
      (finalDecision != null ? safeJson(finalDecision) : null);
    const obsText = observationSummary ? (typeof observationSummary === "string" ? observationSummary : safeJson(observationSummary)) : null;
    const beliefText = beliefUpdates ? safeJson(beliefUpdates) : null;
    if (obsText) lines.push(`- observation_summary: ${obsText}`);
    if (beliefText) lines.push(`- belief_updates: ${beliefText}`);
    lines.push(`- final_decision: ${decisionText ?? "—"}`);
    if (Array.isArray(reflectionNotes) && reflectionNotes.length > 0) {
      lines.push(`- reflection_notes: ${reflectionNotes.slice(0, 3).join(" | ")}${reflectionNotes.length > 3 ? " | ..." : ""}`);
    }
    lines.push("- dialogue_transcript:");
    lines.push(buildDialogueText(dialogueTranscript));
  }
  return lines.join("\n");
}

export function formatAgentBehaviorBlock(agentId: string, meta: AgentItem | undefined, agentState: unknown): string {
  const role = meta?.role_type ?? "agent";
  const header = `【${role}】AgentId：${agentId}`;
  const agentStateRecord = asRecord(agentState);
  if (!agentStateRecord) return `${header}\n本轮快照中暂无决策状态。`;
  const lines: string[] = [header, "决策状态："];
  const selected = pickFirstText(agentStateRecord, ["selected_action", "selectedAction", "action", "final_action"]);
  const lastActions = Array.isArray(agentStateRecord.last_actions ?? agentStateRecord.lastActions)
    ? (agentStateRecord.last_actions ?? agentStateRecord.lastActions)
    : [];
  const pressure = agentStateRecord.pressure_level ?? agentStateRecord.pressureLevel;
  const knowledge = agentStateRecord.knowledge_score ?? agentStateRecord.knowledgeScore;
  lines.push(`- selected_action: ${selected ?? "—"}`);
  if (Array.isArray(lastActions) && lastActions.length > 0) {
    lines.push(`- last_actions: ${lastActions.slice(0, 5).map(String).join(" | ")}${lastActions.length > 5 ? " | ..." : ""}`);
  } else {
    lines.push(`- last_actions: —`);
  }
  lines.push(`- pressure_level: ${pressure ?? "—"}`);
  lines.push(`- knowledge_score: ${knowledge ?? "—"}`);
  return lines.join("\n");
}

export function formatAgentCognitionBlock(agentId: string, cognitionLog: unknown): string {
  const cognitionLogRecord = asRecord(cognitionLog);
  if (!cognitionLogRecord) return `AgentId：${agentId}\n本轮暂无认知与对话日志。`;
  const lines: string[] = [`AgentId：${agentId}`, "认知与对话（文本化）："];
  const sessionKey = cognitionLogRecord.session_key ?? cognitionLogRecord.sessionKey ?? null;
  if (sessionKey) lines.push(`- session_key: ${String(sessionKey)}`);
  const observationSummary = cognitionLogRecord.observation_summary;
  const beliefUpdates = cognitionLogRecord.belief_updates;
  const finalDecision = cognitionLogRecord.final_decision;
  const reflectionNotes = cognitionLogRecord.reflection_notes;
  const dialogueTranscript = cognitionLogRecord.dialogue_transcript;
  const decisionText =
    pickFirstText(finalDecision, ["summary", "decision", "action", "selected_action", "content", "text", "message"]) ??
    (finalDecision != null ? safeJson(finalDecision) : null);
  const obsText = observationSummary ? (typeof observationSummary === "string" ? observationSummary : safeJson(observationSummary)) : null;
  const beliefText = beliefUpdates ? safeJson(beliefUpdates) : null;
  if (obsText) lines.push(`- observation_summary: ${obsText}`);
  if (beliefText) lines.push(`- belief_updates: ${beliefText}`);
  lines.push(`- final_decision: ${decisionText ?? "—"}`);
  if (Array.isArray(reflectionNotes) && reflectionNotes.length > 0) {
    lines.push(`- reflection_notes: ${reflectionNotes.slice(0, 3).join(" | ")}${reflectionNotes.length > 3 ? " | ..." : ""}`);
  }
  lines.push("- dialogue_transcript:");
  lines.push(buildDialogueText(dialogueTranscript));
  return lines.join("\n");
}

export function mapRoundAgentBehaviors(
  agentsList: AgentItem[],
  agentStates: JsonRecord[],
  cognitionLogs: JsonRecord[],
): EvolutionAgentBehavior[] {
  const ids = Array.from(
    new Set([
      ...agentStates.map((x) => getAgentishId(x)).filter((id): id is string => Boolean(id)),
      ...cognitionLogs.map((x) => getAgentishId(x)).filter((id): id is string => Boolean(id)),
    ]),
  );
  return ids.map((aid) => {
    const meta = agentsList.find((a) => a.id === aid);
    const aState = agentStates.find((x) => getAgentishId(x) === aid);
    const cLog = [...cognitionLogs].reverse().find((x) => getAgentishId(x) === aid);
    return {
      agentId: aid,
      roleType: meta?.role_type ?? "agent",
      entityId: meta?.entity_id ?? null,
      text: buildAgentRoundText(aid, meta, aState, cLog),
      behaviorSummary: formatAgentBehaviorBlock(aid, meta, aState),
      cognitionSummary: formatAgentCognitionBlock(aid, cLog),
    };
  });
}

/* ── Small presentational components ── */

export function GraphViewFallback({ compact = false }: { compact?: boolean }) {
  return (
    <div className={cn(
      "flex items-center justify-center rounded-xl border border-dashed border-border bg-muted/20 text-xs text-muted-foreground",
      compact ? "h-[320px]" : "h-[420px]",
    )}>
      图谱加载中...
    </div>
  );
}

export function MarkdownFallback({ className }: { className?: string }) {
  return <div className={cn("text-sm text-muted-foreground", className)}>Markdown 渲染中...</div>;
}

export function StatCard({ label, value }: { label: string; value: number }) {
  return (
    <Card>
      <CardContent className="p-3 text-center">
        <div className="text-2xl font-semibold font-mono">{value}</div>
        <div className="text-[11px] text-muted-foreground mt-0.5">{label}</div>
      </CardContent>
    </Card>
  );
}

export function AgentBehaviorExpandable({ ab }: { ab: EvolutionAgentBehavior }) {
  return (
    <details className="rounded-lg border border-border bg-background p-2">
      <summary className="cursor-pointer text-xs font-medium text-foreground">
        {ab.roleType}{" "}
        <span className="text-muted-foreground font-mono font-normal">({ab.agentId.slice(0, 8)})</span>
      </summary>
      <div className="mt-2 space-y-2 pl-0.5">
        <details className="rounded-md border border-border/80 bg-muted/20 px-2 py-1.5">
          <summary className="cursor-pointer text-[11px] text-muted-foreground">行为与决策</summary>
          <pre className="mt-2 whitespace-pre-wrap text-[11px] text-foreground/90 font-mono">{ab.behaviorSummary ?? "—"}</pre>
        </details>
        <details className="rounded-md border border-border/80 bg-muted/20 px-2 py-1.5">
          <summary className="cursor-pointer text-[11px] text-muted-foreground">思考与认知</summary>
          <pre className="mt-2 whitespace-pre-wrap text-[11px] text-foreground/90 font-mono">{ab.cognitionSummary ?? "—"}</pre>
        </details>
        <details className="rounded-md border border-border/80 bg-muted/20 px-2 py-1.5">
          <summary className="cursor-pointer text-[11px] text-muted-foreground">完整文本</summary>
          <pre className="mt-2 whitespace-pre-wrap text-[11px] text-foreground/90 font-mono">{ab.text}</pre>
        </details>
      </div>
    </details>
  );
}
