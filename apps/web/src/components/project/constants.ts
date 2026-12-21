import { FileText, Network, Users, Play, type LucideIcon } from "lucide-react";
import type { LLMMode } from "@/lib/api";

export type StepKey = "import" | "extract" | "agents" | "simulate";
export type StepEngine = "llm" | "rule" | "local";
export interface StepState {
  status: "idle" | "loading" | "done" | "error";
  message?: string;
  engine?: StepEngine;
}

export function stepEngineFromProvider(p: string | null | undefined): StepEngine | undefined {
  const x = (p || "").trim().toLowerCase();
  if (x === "llm") return "llm";
  if (x === "rule") return "rule";
  return undefined;
}

export function parseStepInt(s: string, fallback: number, min: number, max: number): number {
  const raw = parseInt((s || "").replace(/\D/g, "") || String(fallback), 10);
  if (!Number.isFinite(raw)) return fallback;
  return Math.max(min, Math.min(max, raw));
}

export function linesToList(s: string): string[] {
  return s.split("\n").map((x) => x.trim()).filter(Boolean);
}

export const STEPS: { key: StepKey; label: string; icon: LucideIcon }[] = [
  { key: "import", label: "导入材料", icon: FileText },
  { key: "extract", label: "抽取图谱", icon: Network },
  { key: "agents", label: "图谱与角色", icon: Users },
  { key: "simulate", label: "运行模拟", icon: Play },
];

export const SCENARIO_TYPE_LABELS: Record<string, string> = {
  case_reasoning: "案件推理",
  social_opinion: "舆情推演",
  world_cup_sim: "世界杯叙事推演",
  peer_review: "论文审稿推演",
  three_kingdoms: "三国演义叙事",
  industrial_delivery: "工业决策推演",
  showcase_case: "跨域案例",
};

export function scenarioTypeLabel(t: string): string {
  return SCENARIO_TYPE_LABELS[t] ?? t;
}

export const MODE_OPTIONS: Array<{ value: LLMMode; label: string; hint: string }> = [
  { value: "fast", label: "极速", hint: "优先速度，适合实时推演与快速试跑" },
  { value: "balanced", label: "平衡", hint: "速度与质量均衡，适合常规分析" },
  { value: "deep", label: "深度", hint: "上下文更重，最慢但更偏完整推理" },
];

export const REPORT_TYPE_OPTIONS = [
  { value: "simple", label: "简版", hint: "单次 LLM 生成，段落更少，适合快速交付。" },
  { value: "detailed", label: "详版", hint: "按 section 分段生成，适合正式分析与归档。" },
] as const;

export type EvolutionAgentBehavior = {
  agentId: string;
  roleType: string;
  entityId: string | null;
  text: string;
  behaviorSummary?: string;
  cognitionSummary?: string;
};

export type EvolutionEntry = {
  kind: "initial" | "round";
  title?: string;
  summary?: string;
  round_no: number;
  events: import("@/lib/api").TimelineEvent[];
  agentBehaviors: EvolutionAgentBehavior[];
  nodesAdded: import("@/lib/api").GraphNode[];
  edgesAdded: import("@/lib/api").GraphEdge[];
};

export type JsonRecord = Record<string, unknown>;
