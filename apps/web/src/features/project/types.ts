/**
 * 项目工作台类型定义。
 * 设计参考：notes 第 4 章「项目详情页状态机」。
 *
 * 4 个业务步骤 × 7 个查看 Tab，二者不一一对应：
 *   import 步骤  → overview Tab（材料导入入口）
 *   extract 步骤 → graph / timeline Tab
 *   agents 步骤  → agents Tab
 *   simulate 步骤→ evolution / reports / history Tab
 */

export type StepKey = "import" | "extract" | "agents" | "simulate";

export type StepStatus = "idle" | "loading" | "done" | "error";

export interface StepState {
  status: StepStatus;
  message?: string;
  /** 实际驱动的引擎类型（业务标记） */
  engine?: "llm" | "rule" | "local";
}

export type TabKey =
  | "overview"
  | "graph"
  | "timeline"
  | "agents"
  | "evolution"
  | "reports"
  | "history";

export interface StepDefinition {
  key: StepKey;
  label: string;
  /** Material Symbols 图标名 */
  icon: string;
}

export interface TabDefinition {
  key: TabKey;
  label: string;
  icon: string;
}

export const STEP_DEFINITIONS: StepDefinition[] = [
  { key: "import", label: "Import", icon: "upload_file" },
  { key: "extract", label: "Extract", icon: "auto_awesome" },
  { key: "agents", label: "Agents", icon: "smart_toy" },
  { key: "simulate", label: "Simulate", icon: "play_circle" },
];

export const TAB_DEFINITIONS: TabDefinition[] = [
  { key: "overview", label: "Overview", icon: "dashboard" },
  { key: "graph", label: "Graph", icon: "hub" },
  { key: "timeline", label: "Timeline", icon: "timeline" },
  { key: "agents", label: "Agents", icon: "smart_toy" },
  { key: "evolution", label: "Evolution", icon: "trending_up" },
  { key: "reports", label: "Reports", icon: "description" },
  { key: "history", label: "History", icon: "history" },
];
