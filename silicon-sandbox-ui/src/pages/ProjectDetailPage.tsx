import { Suspense, lazy, useEffect, useMemo, useState, useCallback, useRef } from "react";
import { useParams } from "react-router-dom";
import {
  FileText, Network, Users, Play, GitBranch,
  Loader2, CheckCircle, AlertCircle, Clock, Upload,
  Bot, BarChart3, Trash2,
} from "lucide-react";
import { api, type ProjectDetail, type DocumentItem, type EntityItem, type AgentItem, type GraphData, type GraphNode, type GraphEdge, type TimelineEvent, type SimulationDetailResponse, type SimulationRun, type ReportItem, type LLMMode } from "@/lib/api";
import { cn, formatDate, pct, truncateMiddle, truncateText } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const GraphView = lazy(() => import("@/components/GraphView"));
const ChatMarkdown = lazy(() => import("@/components/ChatMarkdown"));

type StepKey = "import" | "extract" | "agents" | "simulate";
/** LLM / 规则：后端 provider；本地：导入等非模型步骤 */
type StepEngine = "llm" | "rule" | "local";
interface StepState { status: "idle" | "loading" | "done" | "error"; message?: string; engine?: StepEngine }

function stepEngineFromProvider(p: string | null | undefined): StepEngine | undefined {
  const x = (p || "").trim().toLowerCase();
  if (x === "llm") return "llm";
  if (x === "rule") return "rule";
  return undefined;
}

function parseStepInt(s: string, fallback: number, min: number, max: number): number {
  const raw = parseInt((s || "").replace(/\D/g, "") || String(fallback), 10);
  if (!Number.isFinite(raw)) return fallback;
  return Math.max(min, Math.min(max, raw));
}

function linesToList(s: string): string[] {
  return s.split("\n").map((x) => x.trim()).filter(Boolean);
}

const STEPS: { key: StepKey; label: string; icon: typeof FileText }[] = [
  { key: "import", label: "导入材料", icon: FileText },
  { key: "extract", label: "抽取图谱", icon: Network },
  { key: "agents", label: "图谱与角色", icon: Users },
  { key: "simulate", label: "运行模拟", icon: Play },
];

const SCENARIO_TYPE_LABELS: Record<string, string> = {
  case_reasoning: "案件推理",
  social_opinion: "舆情推演",
  world_cup_sim: "世界杯叙事推演",
  peer_review: "论文审稿推演",
  three_kingdoms: "三国演义叙事",
};

function scenarioTypeLabel(t: string): string {
  return SCENARIO_TYPE_LABELS[t] ?? t;
}

const MODE_OPTIONS: Array<{ value: LLMMode; label: string; hint: string }> = [
  { value: "fast", label: "极速", hint: "优先速度，适合实时推演与快速试跑" },
  { value: "balanced", label: "平衡", hint: "速度与质量均衡，适合常规分析" },
  { value: "deep", label: "深度", hint: "上下文更重，最慢但更偏完整推理" },
];

const REPORT_TYPE_OPTIONS = [
  { value: "simple", label: "简版", hint: "单次 LLM 生成，段落更少，适合快速交付。" },
  { value: "detailed", label: "详版", hint: "按 section 分段生成，适合正式分析与归档。" },
] as const;

type EvolutionAgentBehavior = {
  agentId: string;
  roleType: string;
  entityId: string | null;
  text: string;
  behaviorSummary?: string;
  cognitionSummary?: string;
};

type EvolutionEntry = {
  kind: "initial" | "round";
  title?: string;
  summary?: string;
  round_no: number;
  events: TimelineEvent[];
  agentBehaviors: EvolutionAgentBehavior[];
  nodesAdded: GraphNode[];
  edgesAdded: GraphEdge[];
};

type JsonRecord = Record<string, unknown>;

function asRecord(value: unknown): JsonRecord | null {
  if (value == null || typeof value !== "object" || Array.isArray(value)) return null;
  return value as JsonRecord;
}

function asRecordArray(value: unknown): JsonRecord[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => asRecord(item))
    .filter((item): item is JsonRecord => item != null);
}

function getObjectArrayField(value: unknown, key: string): JsonRecord[] {
  const record = asRecord(value);
  return record ? asRecordArray(record[key]) : [];
}

function getAgentishId(value: unknown): string | null {
  const record = asRecord(value);
  if (!record) return null;
  const raw = record.agent_id ?? record.id;
  return raw == null ? null : String(raw);
}

/** 以 run / states / events 推断已累计完成的最高轮次，避免仅依赖 current_round 时内层循环不执行 */
function inferLastCompletedRoundNo(sim: SimulationDetailResponse): number {
  const fromRun = Number(sim.run.current_round) || 0;
  const fromStates = sim.states.length
    ? Math.max(0, ...sim.states.map((s) => Number(s.round_no) || 0))
    : 0;
  const fromEvents = sim.events.length
    ? Math.max(0, ...sim.events.map((e) => (e.round_no != null ? Number(e.round_no) || 0 : 0)))
    : 0;
  return Math.max(fromRun, fromStates, fromEvents, 0);
}

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const pid = id!;
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [entities, setEntities] = useState<EntityItem[]>([]);
  const [agents, setAgents] = useState<AgentItem[]>([]);
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [simulation, setSimulation] = useState<SimulationDetailResponse | null>(null);
  const [simulationRuns, setSimulationRuns] = useState<SimulationRun[]>([]);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [runId, setRunId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [selectedRound, setSelectedRound] = useState<number | null>(null);
  /** 字符串状态：避免 `Number('')||2` 导致输入框无法清空/改数字 */
  const [simRoundsInput, setSimRoundsInput] = useState("2");
  const [simNarrative, setSimNarrative] = useState<string>("");
  const [extractMaxEntities, setExtractMaxEntities] = useState("20");
  const [extractMaxRelationships, setExtractMaxRelationships] = useState("20");
  const [agentInitCountInput, setAgentInitCountInput] = useState("8");
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [agentForm, setAgentForm] = useState({
    role_type: "",
    status: "active",
    role_directive: "",
    narrative_summary: "",
    goals: "",
    beliefs: "",
    traits: "",
    actions: "",
    hidden_facts: "",
    is_perpetrator: false,
  });
  const [agentSaving, setAgentSaving] = useState(false);
  // historyHeight removed (layout moved to dedicated History tab)
  const [historyEditingId, setHistoryEditingId] = useState<string | null>(null);
  const [historyEditingName, setHistoryEditingName] = useState<string>("");
  const [replayRound, setReplayRound] = useState<number | null>(null);
  const [replayGraph, setReplayGraph] = useState<GraphData | null>(null);
  const [replayPlaying, setReplayPlaying] = useState(false);
  const [simView, setSimView] = useState<"new" | "view" | "replay">("new");
  const [replayEntries, setReplayEntries] = useState<EvolutionEntry[]>([]);
  const [replayLoading, setReplayLoading] = useState(false);
  const [replayCurrentRound, setReplayCurrentRound] = useState<number | null>(null);
  const [steps, setSteps] = useState<Record<StepKey, StepState>>({
    import: { status: "idle" }, extract: { status: "idle" },
    agents: { status: "idle" }, simulate: { status: "idle" },
  });

  // 图谱节点提升为 Agent（基于 person 节点）
  const [promoteOpen, setPromoteOpen] = useState(false);
  const [promoteNode, setPromoteNode] = useState<{ id: string; type: string; label: string } | null>(null);
  const [promoteRoleType, setPromoteRoleType] = useState("agent");
  const [promoting, setPromoting] = useState(false);

  // 报告下载与聊天
  const [selectedReportId, setSelectedReportId] = useState<string | null>(null);
  const [chatMessage, setChatMessage] = useState("");
  const [simMode, setSimMode] = useState<LLMMode>("fast");
  const [reportMode, setReportMode] = useState<LLMMode>("fast");
  const [reportType, setReportType] = useState<"simple" | "detailed">("simple");
  const [chatMode, setChatMode] = useState<LLMMode>("balanced");
  const [, setChatAnswer] = useState<string | null>(null);
  const [chatCitations, setChatCitations] = useState<Array<Record<string, unknown>>>([]);
  const [chatLoading, setChatLoading] = useState(false);
  const chatMsgSeqRef = useRef(0);
  const [chatHistory, setChatHistory] = useState<Array<{ id: string; role: "user" | "assistant"; content: string; ts: number }>>([]);

  // 实时仿真演化：图谱持续迭代 + 右侧过程面板可折叠展开
  const [evolutionGraph, setEvolutionGraph] = useState<GraphData | null>(null);
  const [evolutionEntries, setEvolutionEntries] = useState<EvolutionEntry[]>([]);
  const [evolutionRunning, setEvolutionRunning] = useState(false);
  const [evolutionCurrentRound, setEvolutionCurrentRound] = useState<number | null>(null);
  const aliveRef = useRef(true);
  const lastEvoHydrateKeyRef = useRef<string>("");
  /** Tab 正文滚动区：切换页签时回到顶部，避免从「历史」等长页过来后视口停在中间/底部，出现「上方一大片空白」 */
  const tabBodyScrollRef = useRef<HTMLDivElement | null>(null);
  const [evoGraphRepaintKey, setEvoGraphRepaintKey] = useState(0);

  const upStep = useCallback((k: StepKey, s: Partial<StepState>) =>
    setSteps((p) => ({ ...p, [k]: { ...p[k], ...s } })), []);

  useEffect(() => {
    // React 18 StrictMode(dev) 会触发 mount->unmount->mount 的序列；
    // 这里需要在每次 effect 执行时恢复为 true，避免轮询被误判为“中断”。
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
    };
  }, []);

  useEffect(() => {
    api.getProject(pid).then(setProject).catch(console.error);
    api.listDocuments(pid).then((d) => { setDocuments(d); if (d.length > 0) upStep("import", { status: "done", message: `${d.length} 份材料`, engine: "local" }); }).catch(() => {});
    api.listEntities(pid).then((e) => { setEntities(e); if (e.length > 0) upStep("extract", { status: "done", message: `${e.length} 实体` }); }).catch(() => {});
    api.listAgents(pid).then((a) => { setAgents(a); if (a.length > 0) upStep("agents", { status: "done", message: `${a.length} 角色` }); }).catch(() => {});
    api.getGraph(pid).then(setGraph).catch(() => {});
    api.getTimeline(pid).then(setTimeline).catch(() => {});
    api.listReports(pid).then(setReports).catch(() => {});
    api.listSimulations(pid).then(setSimulationRuns).catch(() => {});
  }, [pid, upStep]);

  useEffect(() => {
    if (activeTab !== "evolution") return;
    setEvoGraphRepaintKey((k) => k + 1);
  }, [activeTab]);

  useEffect(() => {
    const el = tabBodyScrollRef.current;
    if (!el) return;
    el.scrollTop = 0;
  }, [activeTab]);

  const entityNameById = useMemo(() => {
    const m: Record<string, string> = {};
    for (const e of entities) m[String(e.id)] = e.name;
    return m;
  }, [entities]);

  const graphNodeLabelById = useMemo(() => {
    const m: Record<string, string> = {};
    for (const n of graph?.nodes ?? []) m[String(n.id)] = n.label || n.type || n.id;
    for (const n of evolutionGraph?.nodes ?? []) m[String(n.id)] = n.label || n.type || n.id;
    for (const entry of evolutionEntries) {
      for (const n of entry.nodesAdded) m[String(n.id)] = n.label || n.type || n.id;
    }
    return m;
  }, [graph, evolutionGraph, evolutionEntries]);

  const selectedReport = useMemo(
    () => reports.find((x) => x.id === selectedReportId) ?? null,
    [reports, selectedReportId],
  );

  const selectedAgent = useMemo(
    () => agents.find((a) => String(a.id) === String(selectedAgentId)) ?? null,
    [agents, selectedAgentId],
  );

  useEffect(() => {
    if (activeTab !== "agents") return;
    if (agents.length === 0) return;
    const ok = selectedAgentId && agents.some((a) => String(a.id) === selectedAgentId);
    if (!ok) setSelectedAgentId(String(agents[0].id));
  }, [activeTab, agents, selectedAgentId]);

  useEffect(() => {
    if (!selectedAgent) return;
    const p = asRecord(selectedAgent.persona_json) ?? {};
    const pt = asRecord(p.private_truth) ?? {};
    const hf = pt.hidden_facts;
    const hiddenLines = Array.isArray(hf) ? hf.map(String).join("\n") : "";
    setAgentForm({
      role_type: selectedAgent.role_type,
      status: selectedAgent.status,
      role_directive: String(p.role_directive || ""),
      narrative_summary: String(p.narrative_summary || ""),
      goals: (selectedAgent.goals_json || []).map(String).join("\n"),
      beliefs: (selectedAgent.beliefs_json || []).map(String).join("\n"),
      traits: (selectedAgent.traits_json || []).map(String).join("\n"),
      actions: (selectedAgent.action_space_json || []).map(String).join("\n"),
      hidden_facts: hiddenLines,
      is_perpetrator: Boolean(pt.is_perpetrator),
    });
  }, [selectedAgent]);

  const handleSaveAgentConfig = async () => {
    if (!selectedAgent) return;
    setAgentSaving(true);
    try {
      const prevP = (selectedAgent.persona_json || {}) as Record<string, unknown>;
      const prevPt = (prevP.private_truth || {}) as Record<string, unknown>;
      const persona_json = {
        ...prevP,
        role_directive: agentForm.role_directive,
        narrative_summary: agentForm.narrative_summary.trim() || null,
        private_truth: {
          ...prevPt,
          is_perpetrator: agentForm.is_perpetrator,
          must_keep_hidden: agentForm.is_perpetrator,
          hidden_facts: linesToList(agentForm.hidden_facts),
        },
      };
      await api.updateAgent(pid, selectedAgent.id, {
        role_type: agentForm.role_type.trim(),
        status: agentForm.status,
        goals_json: linesToList(agentForm.goals),
        beliefs_json: linesToList(agentForm.beliefs),
        traits_json: linesToList(agentForm.traits),
        action_space_json: linesToList(agentForm.actions),
        persona_json,
      });
      const list = await api.listAgents(pid);
      setAgents(list);
    } catch (e) {
      alert(String(e));
    } finally {
      setAgentSaving(false);
    }
  };

  const roundNos = useMemo(() => {
    if (!simulation) return [];
    const nums = new Set<number>();
    for (const s of simulation.states) nums.add(s.round_no);
    for (const ev of simulation.events) if (ev.round_no != null) nums.add(ev.round_no);
    return Array.from(nums).sort((a, b) => a - b);
  }, [simulation]);

  useEffect(() => {
    if (!simulation) return;
    if (roundNos.length === 0) return;
    if (selectedRound == null) setSelectedRound(roundNos[0]);
  }, [simulation, roundNos, selectedRound]);

  // 旧的“轮次右侧静态图谱”视图已被“演化视图”替代，这里不再额外拉取 round graph。

  const handleImportDemo = async () => {
    upStep("import", { status: "loading", message: "正在导入示例..." });
    try {
      if (project?.scenario_type !== "case_reasoning") {
        throw new Error("仅保留案件推理示例材料；其他场景不提供示例/模拟材料导入。");
      }
      await api.importDemo(pid);
      const d = await api.listDocuments(pid);
      setDocuments(d);
      upStep("import", { status: "done", message: `${d.length} 份材料`, engine: "local" });
    } catch (e) { upStep("import", { status: "error", message: String(e) }); }
  };

  const handleExtract = async () => {
    upStep("extract", { status: "loading", message: "正在流式抽取…" });
    setActiveTab("graph");
    setTimeline([]);
    setGraph({ nodes: [], edges: [], stats: { node_count: 0, edge_count: 0 }, metadata: { extract_preview: true } });
    try {
      const maxE = parseStepInt(extractMaxEntities, 20, 1, 500);
      const maxR = parseStepInt(extractMaxRelationships, 20, 1, 2000);
      let streamError: string | null = null;
      await api.extractStream(pid, { max_entities: maxE, max_relationships: maxR }, (ev) => {
        if (ev.type === "progress") {
          setGraph(ev.graph);
          upStep("extract", {
            status: "loading",
            message: `构建图谱：批次 ${ev.batch_index}/${ev.total_batches}`,
          });
        } else if (ev.type === "error") {
          streamError = ev.message;
        } else if (ev.type === "done") {
          const eng = stepEngineFromProvider(ev.provider);
          upStep("extract", {
            status: "done",
            message: `${ev.entity_count} 实体 · ${ev.relationship_count} 关系`,
            ...(eng ? { engine: eng } : {}),
          });
        }
      });
      if (streamError) throw new Error(streamError);
      const [e, g, t] = await Promise.all([api.listEntities(pid), api.getGraph(pid), api.getTimeline(pid)]);
      setEntities(e);
      setGraph(g);
      setTimeline(t);
    } catch (e) {
      upStep("extract", { status: "error", message: String(e) });
    }
  };

  const handleInitAgents = () => {
    upStep("agents", { status: "loading", message: "正在初始化角色..." });
    // 后端初始化角色/Agent（确保后续仿真有 agent 基础数据）
    void (async () => {
      try {
        const maxA = parseStepInt(agentInitCountInput, 8, 1, 64);
        const r = await api.initAgents(pid, { mode: simMode, max_agents: maxA });
        const aeng = stepEngineFromProvider(r.provider);
        upStep("agents", { status: "done", message: `${r.agent_count} 角色`, ...(aeng ? { engine: aeng } : {}) });
        const a = await api.listAgents(pid);
        setAgents(a);
        // 初始化完成后直接打开“角色”视图
        setActiveTab("agents");
      } catch (e) {
        upStep("agents", { status: "error", message: String(e) });
      }
    })();
  };

  const refreshAgentsAndGraph = async () => {
    try {
      const a = await api.listAgents(pid);
      setAgents(a);
      if (a.length > 0) {
        upStep("agents", { status: "done", message: `已提升 ${a.length} 个角色`, engine: "local" });
      } else {
        upStep("agents", { status: "idle", message: "尚未提升 Agent（请点击 person 节点）" });
      }
    } catch { /* ignore */ }

    try {
      const g = await api.getGraph(pid);
      setGraph(g);
    } catch { /* ignore */ }
  };

  const handleGraphTapNode = (node: { id: string; type: string; label: string }) => {
    // 只允许 person 类型提升为 agent
    if (node.type && node.type !== "person") return;
    setPromoteNode({ id: node.id, type: node.type, label: node.label });
    setPromoteRoleType("agent");
    setPromoteOpen(true);
  };

  const handleConfirmPromote = async () => {
    if (!promoteNode) return;
    const role = (promoteRoleType || "").trim();
    if (!role) return;
    // 若该实体已经存在对应 Agent，则避免重复提升导致报错或重复数据
    if (agents.some((a) => String(a.entity_id) === String(promoteNode.id))) {
      setPromoteOpen(false);
      setPromoteNode(null);
      return;
    }
    setPromoting(true);
    try {
      await api.promoteGraphNodeToAgent(pid, promoteNode.id, { entity_id: promoteNode.id, role_type: role });
      setPromoteOpen(false);
      setPromoteNode(null);
      await refreshAgentsAndGraph();
    } catch (e) {
      alert("提升失败: " + String(e));
    } finally {
      setPromoting(false);
    }
  };

  const handleDownloadReport = async (rid: string, format: string = "md") => {
    try {
      await api.downloadReport(pid, rid, format);
    } catch (e) {
      alert("下载失败: " + String(e));
    }
  };

  const handleSendReportChat = async () => {
    if (!selectedReportId) return;
    const msg = chatMessage.trim();
    if (!msg) return;
    setChatLoading(true);
    setChatAnswer(null);
    setChatCitations([]);
    const userId = `${Date.now()}-${chatMsgSeqRef.current++}`;
    const assistantId = `${Date.now()}-${chatMsgSeqRef.current++}`;
    setChatHistory((h) => [
      ...h,
      { id: userId, role: "user", content: msg, ts: Date.now() },
      { id: assistantId, role: "assistant", content: "", ts: Date.now() },
    ]);
    setChatMessage("");
    try {
      await api.chatReportStream(pid, selectedReportId, { message: msg, mode: chatMode }, (ev) => {
        if (ev.type === "token") {
          setChatHistory((h) =>
            h.map((m) => (m.id === assistantId ? { ...m, content: m.content + ev.text } : m)),
          );
        } else if (ev.type === "done") {
          setChatCitations(ev.citations || []);
        } else if (ev.type === "error") {
          setChatHistory((h) =>
            h.map((m) =>
              m.id === assistantId
                ? { ...m, content: m.content ? `${m.content}\n\n[错误] ${ev.message}` : ev.message }
                : m,
            ),
          );
        }
      });
    } catch (e) {
      const err = "对话失败: " + String(e);
      setChatHistory((h) => h.map((m) => (m.id === assistantId ? { ...m, content: err } : m)));
    } finally {
      setChatLoading(false);
    }
  };

  const handleSimulate = async () => {
    lastEvoHydrateKeyRef.current = "";
    upStep("simulate", { status: "loading", message: "正在运行..." });
    setActiveTab("evolution");
    let agentsForSim = agents;
    try {
      setEvolutionRunning(false);
      setEvolutionGraph(null);
      setEvolutionEntries([]);
      setEvolutionCurrentRound(null);
      setSelectedRound(null);
      // 若尚未初始化 Agent，则自动先初始化一次，避免后端 400: no agents available
      if (agents.length === 0) {
        upStep("agents", { status: "loading", message: "自动初始化角色（仿真前置）..." });
        try {
          const maxA = parseStepInt(agentInitCountInput, 8, 1, 64);
          const ir = await api.initAgents(pid, { mode: simMode, max_agents: maxA });
          const a = await api.listAgents(pid);
          setAgents(a);
          agentsForSim = a;
          const ieng = stepEngineFromProvider(ir.provider);
          upStep("agents", { status: "done", message: `${a.length} 角色`, ...(ieng ? { engine: ieng } : {}) });
        } catch (e) {
          upStep("agents", { status: "error", message: `初始化角色失败: ${String(e)}` });
          throw e;
        }
      }

      const parsed = parseInt((simRoundsInput || "2").replace(/\D/g, "") || "2", 10);
      const rounds = Math.max(1, Math.min(10, Number.isFinite(parsed) ? parsed : 2));
      const name = simNarrative.trim() || `模拟_${new Date().toLocaleString()}`;
      const initialGraph = graph ?? null;
      if (initialGraph) {
        setEvolutionGraph(initialGraph);
        setEvolutionEntries([
          {
            kind: "initial",
            title: "初始化图谱",
            summary: `已载入 ${initialGraph.stats?.node_count ?? initialGraph.nodes.length} 个节点与 ${initialGraph.stats?.edge_count ?? initialGraph.edges.length} 条关系，等待第 1 轮交互开始。`,
            round_no: 0,
            events: [],
            agentBehaviors: [],
            nodesAdded: [],
            edgesAdded: [],
          },
        ]);
        setEvolutionCurrentRound(0);
      }

      const r = await api.createSimulation(pid, {
        run_name: name,
        max_rounds: rounds,
        provider: "llm",
        mode: simMode,
      });
      setRunId(r.run_id);
      const rid = r.run_id;
      const simEng = stepEngineFromProvider(r.provider ?? undefined);
      upStep("simulate", { status: "loading", message: "仿真进行中…", ...(simEng ? { engine: simEng } : {}) });

      // 进入实时演化视图：图谱持续迭代 + 右侧过程日志可折叠
      setEvolutionRunning(true);
      setEvolutionEntries(initialGraph ? [{
        kind: "initial",
        title: "初始化图谱",
        summary: `已载入 ${initialGraph.stats?.node_count ?? initialGraph.nodes.length} 个节点与 ${initialGraph.stats?.edge_count ?? initialGraph.edges.length} 条关系，等待第 1 轮交互开始。`,
        round_no: 0,
        events: [],
        agentBehaviors: [],
        nodesAdded: [],
        edgesAdded: [],
      }] : []);
      setEvolutionGraph(initialGraph);
      setEvolutionCurrentRound(initialGraph ? 0 : null);
      setSelectedRound(null);
      setActiveTab("evolution");

      // 实时轮询：每出现新轮，就拉取 round graph + 抽取 agent 行为 + 计算新增节点/边
      let sim: SimulationDetailResponse | null = null;
      let processedRound = 0;
      let prevRoundGraph: GraphData | null = null;
      let lastUiRound = -1;
      const entries: EvolutionEntry[] = initialGraph
        ? [{
            kind: "initial",
            title: "初始化图谱",
            summary: `已载入 ${initialGraph.stats?.node_count ?? initialGraph.nodes.length} 个节点与 ${initialGraph.stats?.edge_count ?? initialGraph.edges.length} 条关系，等待第 1 轮交互开始。`,
            round_no: 0,
            events: [],
            agentBehaviors: [],
            nodesAdded: [],
            edgesAdded: [],
          }]
        : [];
      prevRoundGraph = initialGraph;

      // 注意：此处不使用 aliveRef —— React StrictMode 的 mount/unmount 会把 aliveRef 短暂置为 false，
      // 若在内层 for 里 break，会导致一轮都不写入演化态（表现如幻测完成但演化页全空）。
      for (let attempt = 0; attempt < 120; attempt++) {
        try {
          sim = await api.getSimulation(pid, rid);
        } catch (err) {
          throw new Error(`获取仿真详情失败: ${String(err)}`);
        }

        const progressRound = inferLastCompletedRoundNo(sim);
        const st = String(sim.run.status || "").toLowerCase();
        const done =
          st.includes("complete") ||
          st.includes("done") ||
          st.includes("finished") ||
          st.includes("success") ||
          st.includes("failed") ||
          (typeof sim.run.max_rounds === "number" && progressRound >= sim.run.max_rounds);

        if (progressRound !== lastUiRound) {
          lastUiRound = progressRound;
          upStep("simulate", {
            status: "loading",
            message: `仿真进行中... 当前轮 ${progressRound}`,
            ...(simEng ? { engine: simEng } : {}),
          });
        }

        // 处理从 processedRound+1 到 progressRound 的所有新轮（progressRound 综合 states/events/run）
        for (let rno = processedRound + 1; rno <= progressRound; rno++) {
          const rg = await api.getSimulationRoundGraph(pid, rid, rno);

          const prevNodeIds = new Set((prevRoundGraph?.nodes ?? []).map((n) => n.id));
          const prevEdgeIds = new Set((prevRoundGraph?.edges ?? []).map((e) => e.id));
          const nodesAdded = rg.nodes.filter((n) => !prevNodeIds.has(n.id));
          const edgesAdded = rg.edges.filter((e) => !prevEdgeIds.has(e.id));

          const state = sim.states.find((s) => s.round_no === rno);
          const snapshot = state?.snapshot_json ?? {};
          const agentStates = getObjectArrayField(snapshot, "agent_states");
          const cognitionLogs = getObjectArrayField(snapshot, "agent_cognition_logs");
          const agentBehaviors = mapRoundAgentBehaviors(agentsForSim, agentStates, cognitionLogs);

          const roundEvents = sim.events.filter((ev) => ev.round_no === rno);
          entries.push({
            kind: "round",
            round_no: rno,
            events: roundEvents,
            agentBehaviors,
            nodesAdded,
            edgesAdded,
          });

          prevRoundGraph = rg;
          processedRound = rno;
          setEvolutionGraph(rg);
          setEvolutionCurrentRound(rno);
          setEvolutionEntries([...entries]);
          setSelectedRound(rno);
        }

        setSimulation(sim);

        if (done) break;
        await new Promise((res) => setTimeout(res, 1500));
      }

      if (!sim) {
        // 组件卸载或轮询被中断时，避免误报为接口失败
        throw new Error("仿真轮询被中断（未能获取仿真详情）");
      }
      upStep("simulate", {
        status: "done",
        message: `${inferLastCompletedRoundNo(sim)} 轮 · ${sim.events.length} 事件`,
        ...(simEng ? { engine: simEng } : {}),
      });
      try {
        const runs = await api.listSimulations(pid);
        setSimulationRuns(runs as SimulationRun[]);
      } catch { /* ignore */ }
      // 仿真结束后生成总结报告；先刷新 runs/reports 再切 Tab，避免受控 Tabs 未挂载「报告」导致空白
      try {
        await api.createReport(pid, {
          run_id: rid,
          title: reportType === "simple" ? "仿真简版总结" : "仿真模拟全过程总结",
          mode: reportMode,
          report_type: reportType,
        });
        const reps = await api.listReports(pid);
        const sorted = [...reps].sort(
          (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
        );
        setReports(sorted);
        setSelectedReportId(sorted[0]?.id ?? null);
        setChatAnswer(null);
        setChatCitations([]);
        setActiveTab("evolution");
        const runs2 = await api.listSimulations(pid).catch(() => null);
        if (runs2) setSimulationRuns(runs2);
      } catch {
        setActiveTab("evolution");
      }
    } catch (e) {
      upStep("simulate", { status: "error", message: String(e) });
    } finally {
      setEvolutionRunning(false);
    }
  };

  const handleOpenHistoryRun = async (rid: string) => {
    try {
      setSimView("view");
      setRunId(rid);
      const detail = await api.getSimulation(pid, rid);
      setSimulation(detail);
      setActiveTab("history");
      const rounds = new Set<number>();
      for (const s of detail.states) rounds.add(s.round_no);
      for (const ev of detail.events) if (ev.round_no != null) rounds.add(ev.round_no);
      const firstRound = Array.from(rounds).sort((a, b) => a - b)[0] ?? null;
      setReplayRound(firstRound);
    } catch (e) {
      upStep("simulate", { status: "error", message: `打开历史仿真失败: ${String(e)}` });
    }
  };

  const buildReplayEntries = useCallback(async (rid: string, detail: SimulationDetailResponse) => {
    const roundSet = new Set<number>();
    for (const s of detail.states) roundSet.add(s.round_no);
    for (const ev of detail.events) if (ev.round_no != null) roundSet.add(ev.round_no);
    const rounds = Array.from(roundSet).sort((a, b) => a - b);

    let prev: GraphData | null = null;
    const out: EvolutionEntry[] = [];
    for (const rno of rounds) {
      if (!aliveRef.current) break;
      const rg = await api.getSimulationRoundGraph(pid, rid, rno);
      const prevNodeIds = new Set((prev?.nodes ?? []).map((n) => n.id));
      const prevEdgeIds = new Set((prev?.edges ?? []).map((e) => e.id));
      const nodesAdded = rg.nodes.filter((n) => !prevNodeIds.has(n.id));
      const edgesAdded = rg.edges.filter((e) => !prevEdgeIds.has(e.id));

      const state = detail.states.find((s) => s.round_no === rno);
      const snapshot = state?.snapshot_json ?? {};
      const agentStates = getObjectArrayField(snapshot, "agent_states");
      const cognitionLogs = getObjectArrayField(snapshot, "agent_cognition_logs");
      const agentBehaviors = mapRoundAgentBehaviors(agents, agentStates, cognitionLogs);
      const roundEvents = detail.events.filter((ev) => ev.round_no === rno);

      out.push({ kind: "round", round_no: rno, events: roundEvents, agentBehaviors, nodesAdded, edgesAdded });
      prev = rg;
    }
    return out;
  }, [pid, agents]);

  /** 进入演化 Tab 且本地无缓存时，按 runId 从接口补足（例如仿真完成后自动跳到报告页导致未写入本地 state） */
  useEffect(() => {
    if (activeTab !== "evolution") return;
    if (evolutionGraph != null || evolutionEntries.length > 0) return;
    if (!runId) return;
    if (steps.simulate.status !== "done") return;

    const key = `${pid}:${runId}`;
    if (lastEvoHydrateKeyRef.current === key) return;

    let cancelled = false;
    void (async () => {
      try {
        const detail = await api.getSimulation(pid, runId);
        if (cancelled) return;
        setSimulation(detail);
        const targetRound = inferLastCompletedRoundNo(detail);
        if (targetRound <= 0) return;

        const entries = await buildReplayEntries(runId, detail);
        if (cancelled) return;
        setEvolutionEntries(entries);
        const lastNo = entries.length ? entries[entries.length - 1].round_no : targetRound;
        setEvolutionCurrentRound(lastNo);
        const rg = await api.getSimulationRoundGraph(pid, runId, lastNo);
        if (!cancelled) {
          setEvolutionGraph(rg);
          lastEvoHydrateKeyRef.current = key;
        }
      } catch {
        lastEvoHydrateKeyRef.current = "";
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [activeTab, runId, steps.simulate.status, evolutionGraph, evolutionEntries.length, pid, buildReplayEntries]);

  const scrollReplayToRound = (rno: number) => {
    const el = document.getElementById(`replay-round-${rno}`);
    if (el) el.scrollIntoView({ block: "start", behavior: "smooth" });
  };

  const handleReplay = async (rid: string) => {
    try {
      setActiveTab("history");
      setSimView("replay");
      setReplayPlaying(false);
      setReplayLoading(true);
      setReplayEntries([]);
      setReplayCurrentRound(null);
      setRunId(rid);
      const detail = await api.getSimulation(pid, rid);
      setSimulation(detail);
      const entries = await buildReplayEntries(rid, detail);
      setReplayEntries(entries);
      const first = entries[0]?.round_no ?? null;
      setReplayRound(first);
      setReplayCurrentRound(first);
      if (first != null) scrollReplayToRound(first);
      setReplayLoading(false);

      // auto play from the first round
      setReplayPlaying(true);
      for (const e of entries) {
        if (!aliveRef.current) break;
        setReplayCurrentRound(e.round_no);
        setReplayRound(e.round_no);
        scrollReplayToRound(e.round_no);
        await new Promise((r) => setTimeout(r, 900));
      }
    } catch (e) {
      setReplayLoading(false);
      upStep("simulate", { status: "error", message: `回放失败: ${String(e)}` });
    } finally {
      setReplayPlaying(false);
    }
  };

  // handleBackToNewSim removed (replaced by tabs navigation)

  useEffect(() => {
    if (!runId || replayRound == null) return;
    api.getSimulationRoundGraph(pid, runId, replayRound).then(setReplayGraph).catch(() => {});
  }, [pid, runId, replayRound]);

  const handleDeleteRun = async (rid: string) => {
    try {
      await api.deleteSimulation(pid, rid);
      const runs = await api.listSimulations(pid);
      setSimulationRuns(runs);
      if (String(runId) === String(rid)) {
        setRunId(null);
        setSimulation(null);
        setReplayRound(null);
        setReplayGraph(null);
      }
    } catch (e) {
      upStep("simulate", { status: "error", message: `删除历史失败: ${String(e)}` });
    }
  };

  const handleRenameRun = async (rid: string) => {
    const name = historyEditingName.trim();
    if (!name) return;
    try {
      await api.updateSimulation(pid, rid, { run_name: name });
      const runs = await api.listSimulations(pid);
      setSimulationRuns(runs);
      if (String(runId) === String(rid) && simulation) {
        setSimulation({ ...simulation, run: { ...simulation.run, run_name: name } });
      }
      setHistoryEditingId(null);
      setHistoryEditingName("");
    } catch (e) {
      upStep("simulate", { status: "error", message: `改名失败: ${String(e)}` });
    }
  };

  const handleReplayPlay = async () => {
    if (!simulation) return;
    const sorted = Array.from(new Set(roundNos)).sort((a, b) => a - b);
    if (sorted.length === 0) return;
    setReplayPlaying(true);
    try {
      const startIdx = replayRound != null ? Math.max(0, sorted.indexOf(replayRound)) : 0;
      for (let i = startIdx; i < sorted.length; i++) {
        if (!aliveRef.current) break;
        setReplayCurrentRound(sorted[i]);
        setReplayRound(sorted[i]);
        scrollReplayToRound(sorted[i]);
        await new Promise((r) => setTimeout(r, 900));
      }
    } finally {
      setReplayPlaying(false);
    }
  };

  const handleCreateReport = async () => {
    try {
      await api.createReport(pid, {
        run_id: runId ?? undefined,
        title: reportType === "simple" ? "仿真简版报告" : "仿真详细报告",
        mode: reportMode,
        report_type: reportType,
      });
      const reps = await api.listReports(pid);
      const sorted = [...reps].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
      setReports(sorted);
      setSelectedReportId(sorted[0]?.id ?? null);
      setActiveTab("reports");
    } catch (e) { alert(String(e)); }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    upStep("import", { status: "loading", message: `上传 ${file.name}...` });
    try {
      await api.uploadDocument(pid, file);
      const d = await api.listDocuments(pid);
      setDocuments(d);
      upStep("import", { status: "done", message: `${d.length} 份材料`, engine: "local" });
    } catch (err) { upStep("import", { status: "error", message: String(err) }); }
  };

  const handleDeleteDocument = async (did: string) => {
    const ok = window.confirm("确认删除这份材料？（会同时删除已保存文件）");
    if (!ok) return;
    upStep("import", { status: "loading", message: "正在删除材料..." });
    try {
      await api.deleteDocument(pid, did);
      const d = await api.listDocuments(pid);
      setDocuments(d);
      upStep("import", { status: "done", message: `${d.length} 份材料`, engine: "local" });
    } catch (e) {
      upStep("import", { status: "error", message: String(e) });
    }
  };

  if (!project) return <div className="flex justify-center py-20"><Loader2 className="w-6 h-6 animate-spin text-emerald-500" /></div>;

  return (
    <>
      <div className="flex h-full">
      {/* Left panel: steps */}
      <div className="w-64 border-r border-border p-4 shrink-0 flex flex-col gap-1">
        <h3 className="text-[11px] uppercase tracking-wider text-muted-foreground mb-2 px-2">分析流程</h3>
        {STEPS.map((step, idx) => {
          const st = steps[step.key];
          const Icon = step.icon;
          const stepBlocked = idx > 0 && steps[STEPS[idx - 1].key].status !== "done";
          const rowClass = cn(
            "flex items-center gap-2 px-2.5 py-2.5 rounded-md text-sm text-left relative w-full",
            st.status === "done" && "bg-emerald-500/10",
            st.status === "loading" && "bg-emerald-500/5",
            st.status === "error" && "bg-destructive/10",
            stepBlocked && st.status === "idle" && "opacity-40",
          );
          return (
            <div key={step.key} className={rowClass} role="status" aria-label={step.label}>
              {st.status === "loading" ? <Loader2 className="w-4 h-4 animate-spin text-emerald-500 shrink-0" /> :
               st.status === "done" ? <CheckCircle className="w-4 h-4 text-emerald-500 shrink-0" /> :
               st.status === "error" ? <AlertCircle className="w-4 h-4 text-destructive shrink-0" /> :
               <Icon className="w-4 h-4 text-muted-foreground shrink-0" />}
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5 flex-wrap">
                  <span className="font-medium text-xs">{step.label}</span>
                  {st.engine === "llm" && (
                    <Badge variant="secondary" className="text-[9px] px-1 py-0 h-4 font-normal shrink-0 bg-violet-500/15 text-violet-700 dark:text-violet-300 border-0">
                      LLM
                    </Badge>
                  )}
                  {st.engine === "rule" && (
                    <Badge variant="secondary" className="text-[9px] px-1 py-0 h-4 font-normal shrink-0 bg-amber-500/15 text-amber-800 dark:text-amber-200 border-0">
                      规则
                    </Badge>
                  )}
                  {st.engine === "local" && (
                    <Badge variant="secondary" className="text-[9px] px-1 py-0 h-4 font-normal shrink-0 border-border text-muted-foreground">
                      本地
                    </Badge>
                  )}
                </div>
                {st.message && <div className="text-[10px] text-muted-foreground truncate">{st.message}</div>}
              </div>
            </div>
          );
        })}

        <Separator className="my-2" />
        <p className="text-[10px] text-muted-foreground px-2 leading-snug">
          左侧仅展示各步进度，不可点击。材料与抽取在「概览」；角色编辑与「开始模拟」在「角色管理」，开始后自动进入「演化」查看图谱与 Agent 过程。
        </p>

        {steps.simulate.status === "done" && (
          <p className="px-2 text-[10px] text-muted-foreground leading-snug">
            仿真完成后，可在「演化」页右上角点击「生成报告」。
          </p>
        )}
      </div>

      {/* Main content */}
      <div className="flex-1 overflow-hidden flex flex-col">
        {/* Header */}
        <div className="px-6 py-3 border-b border-border flex items-center gap-3">
          <h1 className="font-semibold">{project.name}</h1>
          <Badge variant="secondary" className="text-[10px]">
            {scenarioTypeLabel(project.scenario_type)}
          </Badge>
          <Badge variant="outline" className="text-[10px]">{project.status}</Badge>
        </div>

        {/* Tabs */}
        <Tabs value={activeTab} onValueChange={setActiveTab} className="flex-1 flex flex-col overflow-hidden">
          <TabsList className="rounded-none border-b border-border bg-transparent px-6 h-9 justify-start gap-0">
            <TabsTrigger value="overview" className="text-xs data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-emerald-500 rounded-none">概览</TabsTrigger>
            {(graph != null || steps.extract.status === "loading") && (
              <TabsTrigger value="graph" className="text-xs data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-emerald-500 rounded-none">图谱</TabsTrigger>
            )}
            {(timeline.length > 0 || steps.extract.status === "loading") && (
              <TabsTrigger value="timeline" className="text-xs data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-emerald-500 rounded-none">时间线</TabsTrigger>
            )}
            <TabsTrigger value="agents" className="text-xs data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-emerald-500 rounded-none">角色管理</TabsTrigger>
            <TabsTrigger value="evolution" className="text-xs data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-emerald-500 rounded-none">演化</TabsTrigger>
            <TabsTrigger value="reports" className="text-xs data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-emerald-500 rounded-none">
              报告
              {reports.length > 0 && (
                <span className="ml-1 text-muted-foreground font-mono text-[10px]">{reports.length}</span>
              )}
            </TabsTrigger>
            <TabsTrigger value="history" className="text-xs data-[state=active]:bg-transparent data-[state=active]:shadow-none data-[state=active]:border-b-2 data-[state=active]:border-emerald-500 rounded-none">历史</TabsTrigger>
          </TabsList>

          <div ref={tabBodyScrollRef} className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden">
            <div className="p-6">
              {activeTab === "overview" && (
                <>
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
                  <StatCard label="文档" value={documents.length} />
                  <StatCard label="实体" value={entities.length} />
                  <StatCard label="角色" value={agents.length} />
                  <StatCard label="事件" value={timeline.length} />
                </div>
                {project.description && (
                  <Card className="mb-6"><CardContent className="p-4 text-sm text-muted-foreground">{project.description}</CardContent></Card>
                )}

                <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 mb-6">
                  <Card className="border-border/80">
                    <CardContent className="p-5 space-y-3">
                      <div className="text-sm font-semibold">导入材料</div>
                      <p className="text-xs text-muted-foreground leading-snug">
                        支持示例导入或本地上传。材料列表可在下方管理（删除/增补）。
                      </p>
                      <div className="flex flex-col sm:flex-row gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          className="justify-start h-9 text-xs"
                          disabled={steps.import.status === "loading" || project?.scenario_type !== "case_reasoning"}
                          onClick={() => void handleImportDemo()}
                        >
                          <FileText className="w-3.5 h-3.5 mr-2 shrink-0" />
                          导入示例材料
                        </Button>
                        <label className="flex flex-1 flex-col items-center justify-center gap-1 rounded-md border border-dashed border-border py-2.5 px-2 text-xs text-muted-foreground hover:bg-muted/40 cursor-pointer transition-colors">
                          <span className="flex items-center gap-1.5">
                            <Upload className="w-3.5 h-3.5" />
                            上传本地文件
                          </span>
                          <input type="file" className="hidden" onChange={handleUpload} accept=".pdf,.docx,.txt,.md,.json,.csv" />
                        </label>
                      </div>
                    </CardContent>
                  </Card>

                  <Card className="border-border/80">
                    <CardContent className="p-5 space-y-3">
                      <div className="text-sm font-semibold">抽取图谱（LLM）</div>
                      <p className="text-xs text-muted-foreground leading-snug">
                        点击开始后切换到「图谱」页签并流式显示构建过程；完成后可切换到时间线查看事件。
                      </p>
                      <div className="grid grid-cols-2 gap-2">
                        <div className="space-y-1 min-w-0">
                          <Label className="text-[10px] text-muted-foreground">实体上限</Label>
                          <Input
                            className="h-8 text-xs"
                            inputMode="numeric"
                            value={extractMaxEntities}
                            onChange={(e) => setExtractMaxEntities(e.target.value)}
                          />
                        </div>
                        <div className="space-y-1 min-w-0">
                          <Label className="text-[10px] text-muted-foreground">关系上限</Label>
                          <Input
                            className="h-8 text-xs"
                            inputMode="numeric"
                            value={extractMaxRelationships}
                            onChange={(e) => setExtractMaxRelationships(e.target.value)}
                          />
                        </div>
                      </div>
                      <Button
                        type="button"
                        size="sm"
                        className="w-full h-9 text-xs bg-emerald-600 hover:bg-emerald-700 text-white"
                        disabled={steps.import.status !== "done" || steps.extract.status === "loading"}
                        onClick={() => void handleExtract()}
                      >
                        {steps.extract.status === "loading" ? (
                          <><Loader2 className="w-3.5 h-3.5 mr-2 animate-spin" /> 抽取中…</>
                        ) : (
                          <><Network className="w-3.5 h-3.5 mr-2" /> 开始 LLM 抽取</>
                        )}
                      </Button>
                    </CardContent>
                  </Card>
                </div>

                {documents.length > 0 && (
                  <Card className="border-border/80">
                    <CardContent className="p-5 space-y-2">
                      <div className="text-sm font-semibold flex items-center justify-between gap-2">
                        <span>已导入材料</span>
                        <Badge variant="secondary" className="text-[10px]">{documents.length}</Badge>
                      </div>
                      <ScrollArea className="h-[220px] pr-2">
                        <div className="space-y-1">
                          {documents.map((d) => (
                            <div key={d.id} className="flex items-center gap-2 px-2 py-2 rounded-md text-xs text-muted-foreground hover:bg-muted/50 group border border-transparent hover:border-border">
                              <FileText className="w-3.5 h-3.5 shrink-0" />
                              <span className="truncate flex-1">{d.name}</span>
                              <Badge variant="outline" className="text-[9px] shrink-0">{d.parse_status}</Badge>
                              <button
                                type="button"
                                className="shrink-0 p-1 rounded opacity-60 group-hover:opacity-100 text-muted-foreground hover:text-destructive"
                                onClick={() => handleDeleteDocument(d.id)}
                                title="删除材料"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          ))}
                        </div>
                      </ScrollArea>
                    </CardContent>
                  </Card>
                )}
                </>
              )}

              {activeTab === "graph" && (
                <>
                <Card className="mb-4 border-border/80">
                  <CardContent className="p-4 flex flex-col lg:flex-row lg:items-end gap-4">
                    <div className="flex-1 space-y-1 min-w-0">
                      <div className="text-sm font-semibold">角色初始化（LLM）</div>
                      <p className="text-[11px] text-muted-foreground leading-snug">
                        在图谱构建完成后，可在此一键生成角色；完成后自动进入「角色管理」以编辑提示词与行动空间。
                      </p>
                    </div>
                    <div className="flex flex-col sm:flex-row gap-2 sm:items-end shrink-0">
                      <div className="space-y-1 w-full sm:w-32">
                        <Label className="text-[10px] text-muted-foreground">角色个数上限</Label>
                        <Input
                          className="h-8 text-xs"
                          inputMode="numeric"
                          value={agentInitCountInput}
                          onChange={(e) => setAgentInitCountInput(e.target.value)}
                        />
                      </div>
                      <Button
                        type="button"
                        size="sm"
                        className="h-9 text-xs whitespace-nowrap"
                        variant="secondary"
                        disabled={steps.extract.status !== "done" || steps.agents.status === "loading"}
                        onClick={() => handleInitAgents()}
                      >
                        {steps.agents.status === "loading" ? (
                          <><Loader2 className="w-3.5 h-3.5 mr-2 animate-spin" /> 初始化中…</>
                        ) : (
                          <><Users className="w-3.5 h-3.5 mr-2" /> 初始化角色</>
                        )}
                      </Button>
                    </div>
                  </CardContent>
                </Card>
                <div className="h-[520px]">
                  <Suspense fallback={<GraphViewFallback />}>
                    <GraphView graph={graph} onTapNode={handleGraphTapNode} />
                  </Suspense>
                </div>
                <div className="text-xs text-muted-foreground mt-3 px-1">
                  提示：点击图谱中的「人物」节点即可提升为 Agent（用于后续运行模拟与逐轮总结）。
                </div>
                </>
              )}

              {activeTab === "timeline" && (
                <>
                <h2 className="text-lg font-semibold flex items-center gap-2 mb-4"><Clock className="w-5 h-5 text-emerald-500" />时间线 ({timeline.length})</h2>
                <div className="relative pl-6">
                  <div className="absolute left-2 top-0 bottom-0 w-px bg-border" />
                  <div className="space-y-3">
                    {timeline.map((ev) => (
                      <div key={ev.id} className="relative">
                        <div className="absolute -left-4 top-2.5 w-2.5 h-2.5 rounded-full border-2 border-background" style={{
                          backgroundColor: (ev.importance_score ?? 0) > 0.8 ? "#ef4444" : (ev.importance_score ?? 0) > 0.6 ? "#f59e0b" : "#22c55e"
                        }} />
                        <Card><CardContent className="p-3">
                          <div className="flex items-center justify-between mb-1">
                            <span className="text-sm font-medium">{ev.title}</span>
                            <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
                              {ev.happened_at_label && <span>{ev.happened_at_label}</span>}
                              <Badge variant="outline" className="text-[9px]">{ev.event_type}</Badge>
                            </div>
                          </div>
                          {ev.description && <p className="text-xs text-muted-foreground">{ev.description}</p>}
                        </CardContent></Card>
                      </div>
                    ))}
                  </div>
                </div>
                </>
              )}

              {activeTab === "agents" && (
                <>
                <div className="flex items-start justify-between gap-3 mb-4">
                  <div>
                    <h2 className="text-lg font-semibold flex items-center gap-2"><Bot className="w-5 h-5 text-emerald-500" />角色管理</h2>
                    <p className="text-xs text-muted-foreground mt-1 max-w-xl">
                      为每个角色编辑「行动原则 / 叙事摘要」、目标、信念、特质与行动空间；保存后将写入后端并参与后续仿真推理。
                    </p>
                  </div>
                  <Button variant="outline" size="sm" className="shrink-0" onClick={() => setActiveTab("graph")}>
                    去图谱初始化
                  </Button>
                </div>

                <Card className="mb-4 border-emerald-500/25 bg-emerald-500/[0.04]">
                  <CardContent className="p-4 space-y-3">
                    <div className="text-sm font-semibold flex items-center gap-2">
                      <Play className="w-4 h-4 text-emerald-500" />
                      下一步：运行模拟
                    </div>
                    <p className="text-[11px] text-muted-foreground leading-relaxed">
                      配置论述与轮数后点击开始，将跳转到「演化」页实时查看图谱与 Agent 逐轮行为；历史 run 与回放仍在「历史」页。
                    </p>
                    <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.85fr)_minmax(0,0.85fr)] gap-3">
                      <div className="space-y-1 min-w-0">
                        <Label className="text-[10px] text-muted-foreground">论述（写入 run 名称）</Label>
                        <Input
                          className="h-9 text-xs"
                          value={simNarrative}
                          onChange={(e) => setSimNarrative(e.target.value)}
                          placeholder="例如：围绕某个目标的推演论述..."
                        />
                      </div>
                      <div className="space-y-1 min-w-0">
                        <Label className="text-[10px] text-muted-foreground">轮数（1–10）</Label>
                        <Input
                          className="h-9 text-xs"
                          value={simRoundsInput}
                          onChange={(e) => setSimRoundsInput(e.target.value.replace(/\D/g, "").slice(0, 2))}
                          onBlur={() => {
                            const n = Math.max(1, Math.min(10, parseInt(simRoundsInput || "2", 10) || 2));
                            setSimRoundsInput(String(n));
                          }}
                          inputMode="numeric"
                          placeholder="2"
                        />
                      </div>
                      <div className="space-y-1 min-w-0">
                        <Label className="text-[10px] text-muted-foreground">仿真模式</Label>
                        <Select value={simMode} onValueChange={(v) => setSimMode(v as LLMMode)}>
                          <SelectTrigger className="h-9 text-xs">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            {MODE_OPTIONS.map((opt) => (
                              <SelectItem key={opt.value} value={opt.value}>
                                {opt.label}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <div className="text-[10px] text-muted-foreground leading-snug">
                          {MODE_OPTIONS.find((opt) => opt.value === simMode)?.hint}
                        </div>
                      </div>
                    </div>
                    <div className="rounded-lg border border-border/80 bg-background/70 px-3 py-2 text-[11px] text-muted-foreground">
                      当前配置：<span className="text-foreground">{MODE_OPTIONS.find((opt) => opt.value === simMode)?.label}</span> 模式，优先真实 LLM 决策；
                      报告生成默认使用 <span className="text-foreground">{MODE_OPTIONS.find((opt) => opt.value === reportMode)?.label}</span> 模式。
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Button type="button" onClick={() => void handleSimulate()} disabled={steps.simulate.status === "loading"}>
                        {steps.simulate.status === "loading" ? <><Loader2 className="w-3.5 h-3.5 mr-2 animate-spin" />运行中…</> : "开始模拟"}
                      </Button>
                      <Button type="button" variant="outline" size="sm" onClick={() => { setActiveTab("evolution"); }}>
                        打开演化页
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          void api
                            .listSimulations(pid)
                            .then((runs) => {
                              setSimulationRuns(runs);
                              setActiveTab("history");
                            })
                            .catch(() => setActiveTab("history"));
                        }}
                      >
                        历史与回放
                      </Button>
                    </div>
                    {steps.simulate.status === "error" && (
                      <div className="text-xs text-destructive">{steps.simulate.message}</div>
                    )}
                  </CardContent>
                </Card>

                {agents.length === 0 ? (
                  <Card>
                    <CardContent className="p-8 text-sm text-muted-foreground text-center space-y-3">
                      <div>尚无角色。请先在「概览」完成抽取，再到「图谱」页点击「初始化角色」。</div>
                      <div className="flex justify-center gap-2">
                        <Button type="button" variant="secondary" size="sm" onClick={() => setActiveTab("overview")}>
                          前往概览
                        </Button>
                        <Button type="button" size="sm" onClick={() => setActiveTab("graph")}>
                          前往图谱
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                ) : (
                  <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-4 min-h-[560px]">
                    <Card className="border-border/80 h-full min-h-0 flex flex-col">
                      <CardContent className="p-3 flex flex-col min-h-0 flex-1">
                        <div className="text-xs font-semibold px-1 mb-2 shrink-0">角色列表</div>
                        <ScrollArea className="flex-1 pr-2">
                          <div className="space-y-1">
                            {agents.map((a) => {
                              const label = entityNameById[String(a.entity_id)] || `实体 ${String(a.entity_id).slice(0, 8)}…`;
                              const sel = String(selectedAgentId) === String(a.id);
                              return (
                                <button
                                  key={a.id}
                                  type="button"
                                  onClick={() => setSelectedAgentId(String(a.id))}
                                  className={cn(
                                    "w-full text-left rounded-md border px-2.5 py-2 text-xs transition-colors",
                                    sel ? "border-emerald-500/50 bg-emerald-500/10" : "border-border hover:bg-muted/50",
                                  )}
                                >
                                  <div className="font-medium truncate">{label}</div>
                                  <div className="text-[10px] text-muted-foreground truncate">{a.role_type} · {a.init_source}</div>
                                </button>
                              );
                            })}
                          </div>
                        </ScrollArea>
                      </CardContent>
                    </Card>

                    <Card className="border-border/80 min-h-0">
                      <CardContent className="p-5 space-y-4">
                        {selectedAgent ? (
                          <>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="text-sm font-semibold">
                                {entityNameById[String(selectedAgent.entity_id)] || "未命名实体"}
                              </div>
                              <div className="flex gap-2">
                                <Button
                                  type="button"
                                  size="sm"
                                  disabled={agentSaving}
                                  onClick={() => void handleSaveAgentConfig()}
                                >
                                  {agentSaving ? <><Loader2 className="w-3.5 h-3.5 mr-2 animate-spin" />保存中…</> : "保存到后端"}
                                </Button>
                              </div>
                            </div>

                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                              <div className="space-y-1">
                                <Label className="text-[10px] text-muted-foreground">角色类型 role_type</Label>
                                <Input
                                  className="h-9 text-xs"
                                  value={agentForm.role_type}
                                  onChange={(e) => setAgentForm((p) => ({ ...p, role_type: e.target.value }))}
                                />
                              </div>
                              <div className="space-y-1">
                                <Label className="text-[10px] text-muted-foreground">状态</Label>
                                <Select
                                  value={agentForm.status}
                                  onValueChange={(v) => setAgentForm((p) => ({ ...p, status: v }))}
                                >
                                  <SelectTrigger className="h-9 text-xs">
                                    <SelectValue />
                                  </SelectTrigger>
                                  <SelectContent>
                                    <SelectItem value="active">active</SelectItem>
                                    <SelectItem value="inactive">inactive</SelectItem>
                                  </SelectContent>
                                </Select>
                              </div>
                            </div>

                            <div className="space-y-1">
                              <Label className="text-[10px] text-muted-foreground">行动原则 role_directive（注入提示词）</Label>
                              <Textarea
                                className="min-h-[72px] text-xs"
                                value={agentForm.role_directive}
                                onChange={(e) => setAgentForm((p) => ({ ...p, role_directive: e.target.value }))}
                              />
                            </div>

                            <div className="space-y-1">
                              <Label className="text-[10px] text-muted-foreground">叙事摘要 narrative_summary</Label>
                              <Textarea
                                className="min-h-[56px] text-xs"
                                value={agentForm.narrative_summary}
                                onChange={(e) => setAgentForm((p) => ({ ...p, narrative_summary: e.target.value }))}
                              />
                            </div>

                            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                              <div className="space-y-1">
                                <Label className="text-[10px] text-muted-foreground">目标 goals_json（每行一条）</Label>
                                <Textarea
                                  className="min-h-[120px] text-xs font-mono"
                                  value={agentForm.goals}
                                  onChange={(e) => setAgentForm((p) => ({ ...p, goals: e.target.value }))}
                                />
                              </div>
                              <div className="space-y-1">
                                <Label className="text-[10px] text-muted-foreground">信念 beliefs_json（每行一条）</Label>
                                <Textarea
                                  className="min-h-[120px] text-xs font-mono"
                                  value={agentForm.beliefs}
                                  onChange={(e) => setAgentForm((p) => ({ ...p, beliefs: e.target.value }))}
                                />
                              </div>
                            </div>

                            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                              <div className="space-y-1">
                                <Label className="text-[10px] text-muted-foreground">特质 traits_json（每行一条）</Label>
                                <Textarea
                                  className="min-h-[100px] text-xs font-mono"
                                  value={agentForm.traits}
                                  onChange={(e) => setAgentForm((p) => ({ ...p, traits: e.target.value }))}
                                />
                              </div>
                              <div className="space-y-1">
                                <Label className="text-[10px] text-muted-foreground">行动空间 action_space_json（每行一条）</Label>
                                <Textarea
                                  className="min-h-[100px] text-xs font-mono"
                                  value={agentForm.actions}
                                  onChange={(e) => setAgentForm((p) => ({ ...p, actions: e.target.value }))}
                                />
                              </div>
                            </div>

                            <div className="rounded-lg border border-border/80 p-3 space-y-2 bg-muted/20">
                              <div className="text-xs font-semibold">私密叙事（案件推理）</div>
                              <label className="flex items-center gap-2 text-xs cursor-pointer select-none">
                                <input
                                  type="checkbox"
                                  className="rounded border-border"
                                  checked={agentForm.is_perpetrator}
                                  onChange={(e) => setAgentForm((p) => ({ ...p, is_perpetrator: e.target.checked }))}
                                />
                                标记为主要涉案者（主嫌，影响 private_truth）
                              </label>
                              <div className="space-y-1">
                                <Label className="text-[10px] text-muted-foreground">hidden_facts（每行一条）</Label>
                                <Textarea
                                  className="min-h-[88px] text-xs font-mono"
                                  value={agentForm.hidden_facts}
                                  onChange={(e) => setAgentForm((p) => ({ ...p, hidden_facts: e.target.value }))}
                                />
                              </div>
                            </div>
                          </>
                        ) : (
                          <div className="text-sm text-muted-foreground">请选择左侧角色。</div>
                        )}
                      </CardContent>
                    </Card>
                  </div>
                )}
                </>
              )}

              {activeTab === "history" && (
              <div className="flex flex-col min-h-0 overflow-hidden h-[calc(100dvh-8.5rem)] max-h-[calc(100dvh-8.5rem)] min-h-[480px]">
                <div className="flex items-center justify-between gap-3 shrink-0 mb-3">
                  <h2 className="text-lg font-semibold flex items-center gap-2">
                    <GitBranch className="w-5 h-5 text-emerald-500" />
                    历史与回放
                  </h2>
                  <Button variant="outline" size="sm" onClick={() => void api.listSimulations(pid).then(setSimulationRuns).catch(() => {})}>
                    刷新
                  </Button>
                </div>

                <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[minmax(200px,240px)_1fr] gap-3">
                  <div className="min-w-0 min-h-0 flex flex-col overflow-hidden rounded-xl border border-border bg-card">
                    <div className="px-3 py-2.5 border-b border-border flex items-center justify-between gap-2 shrink-0">
                      <div className="text-sm font-semibold">主世界线</div>
                      <Badge variant="secondary" className="text-[10px]">{simulationRuns.length} 条</Badge>
                    </div>
                    <div className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden pr-1">
                      <div className="p-2 space-y-2">
                        {simulationRuns.map((r) => (
                          <div
                            key={r.id}
                            className={[
                              "rounded-lg border px-2.5 py-2 transition-colors",
                              String(r.id) === String(runId) ? "border-emerald-500/40 bg-emerald-500/5" : "border-border hover:bg-secondary",
                            ].join(" ")}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <button type="button" onClick={() => void handleOpenHistoryRun(String(r.id))} className="min-w-0 text-left flex-1">
                                <div className="text-xs font-medium truncate">{r.run_name}</div>
                                <div className="text-[10px] text-muted-foreground mt-0.5 flex items-center justify-between gap-2">
                                  <span className="truncate">{r.status}</span>
                                  <span className="shrink-0">{r.created_at ? formatDate(r.created_at) : "—"}</span>
                                </div>
                              </button>
                              <div className="shrink-0 flex flex-col items-end gap-1">
                                <div className="text-[10px] text-muted-foreground font-mono">{r.current_round}/{r.max_rounds}</div>
                                <div className="flex flex-wrap items-center justify-end gap-1">
                                  <Button size="sm" className="h-7 text-[11px] px-2" onClick={() => void handleReplay(String(r.id))} disabled={replayLoading}>回放</Button>
                                  <Button size="sm" variant="outline" className="h-7 text-[11px] px-2" onClick={() => { setHistoryEditingId(String(r.id)); setHistoryEditingName(r.run_name); }}>改名</Button>
                                  <Button size="sm" variant="destructive" className="h-7 text-[11px] px-2" onClick={() => void handleDeleteRun(String(r.id))}>删除</Button>
                                </div>
                              </div>
                            </div>
                            {historyEditingId === String(r.id) && (
                              <div className="mt-2 flex flex-col gap-2 sm:flex-row sm:items-center">
                                <Input value={historyEditingName} onChange={(e) => setHistoryEditingName(e.target.value)} className="h-8 text-xs" />
                                <Button size="sm" variant="outline" className="h-8" onClick={() => void handleRenameRun(String(r.id))}>保存</Button>
                                <Button size="sm" variant="ghost" className="h-8" onClick={() => { setHistoryEditingId(null); setHistoryEditingName(""); }}>取消</Button>
                              </div>
                            )}
                          </div>
                        ))}
                        {simulationRuns.length === 0 && (
                          <div className="text-xs text-muted-foreground text-center py-10">暂无历史记录</div>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="min-w-0 min-h-0 flex flex-col overflow-hidden rounded-xl border border-border bg-card">
                    <div className="px-3 py-2.5 border-b border-border flex items-center justify-between gap-2 shrink-0">
                      <div className="min-w-0">
                        <div className="text-sm font-semibold truncate">{simulation?.run?.run_name || "未选择历史记录"}</div>
                        <div className="text-[11px] text-muted-foreground font-mono truncate">{runId ? `run_id: ${runId}` : "左侧选择记录；查看=静态轮次，回放=逐轮面板"}</div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <Button size="sm" className="h-8" variant={simView === "view" ? "default" : "outline"} onClick={() => setSimView("view")} disabled={!runId}>查看</Button>
                        <Button size="sm" className="h-8" variant={simView === "replay" ? "default" : "outline"} onClick={() => setSimView("replay")} disabled={!runId}>回放</Button>
                      </div>
                    </div>

                    <div className="flex-1 min-h-0 flex flex-col overflow-hidden">
                      {!simulation ? (
                        <div className="text-xs text-muted-foreground py-10 text-center">请选择左侧历史记录</div>
                      ) : (
                        <>
                          <div className="shrink-0 flex flex-wrap items-end gap-2 px-3 py-2 border-b border-border bg-muted/20">
                            <div className="flex-1 min-w-[180px]">
                              <div className="text-[10px] uppercase tracking-wider text-muted-foreground mb-1">轮数</div>
                              <div className="flex flex-wrap gap-1">
                                {roundNos.map((r) => (
                                  <button
                                    key={r}
                                    type="button"
                                    onClick={() => { setReplayRound(r); setSelectedRound(r); setReplayCurrentRound(r); }}
                                    className={[
                                      "px-2 py-0.5 rounded-md text-xs border transition-colors font-mono",
                                      (replayRound === r || selectedRound === r) ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200" : "border-border bg-background text-muted-foreground hover:text-foreground",
                                    ].join(" ")}
                                  >
                                    {r}
                                  </button>
                                ))}
                              </div>
                            </div>
                            {simView === "replay" && (
                              <div className="flex flex-wrap items-center gap-2 pb-0.5">
                                <Button size="sm" className="h-8" variant="outline" onClick={() => setReplayPlaying(false)} disabled={!replayPlaying}>暂停</Button>
                                <Button size="sm" className="h-8" onClick={() => void handleReplayPlay()} disabled={replayPlaying || roundNos.length === 0}>播放</Button>
                                <span className="text-[11px] text-muted-foreground whitespace-nowrap">
                                  当前轮：{replayCurrentRound ?? replayRound ?? "—"}
                                </span>
                              </div>
                            )}
                          </div>

                          <div className="shrink-0 h-[320px] sm:h-[360px] px-3 py-2 border-b border-border bg-background isolate">
                            <div className="h-full w-full rounded-lg border border-border overflow-hidden bg-card relative">
                              <Suspense fallback={<GraphViewFallback compact />}>
                                <GraphView graph={replayGraph} compact />
                              </Suspense>
                            </div>
                          </div>

                          {simView === "replay" && (
                            <div className="flex-1 min-h-0 flex flex-col overflow-hidden bg-muted/10">
                              <div className="px-3 py-2 border-b border-border flex items-center justify-between gap-2 shrink-0">
                                <div className="text-sm font-semibold flex items-center gap-2">
                                  <Bot className="w-4 h-4 text-emerald-500" />
                                  逐轮面板
                                </div>
                                {replayLoading && (
                                  <span className="text-xs text-muted-foreground flex items-center gap-2">
                                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                    构建中...
                                  </span>
                                )}
                              </div>
                              <div className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden">
                                <div className="p-3 space-y-2 pb-8">
                                  {replayEntries.map((entry) => (
                                    <details
                                      key={entry.round_no}
                                      id={`replay-round-${entry.round_no}`}
                                      open={entry.round_no === replayCurrentRound}
                                      className={[
                                        "rounded-xl border bg-card p-3",
                                        entry.round_no === replayCurrentRound ? "border-emerald-500/40" : "border-border",
                                      ].join(" ")}
                                    >
                                      <summary className="cursor-pointer flex items-center justify-between gap-3">
                                        <span className="font-mono text-sm">Round {entry.round_no}</span>
                                        <span className="text-xs text-muted-foreground">+{entry.nodesAdded.length} 节点 · +{entry.edgesAdded.length} 关系</span>
                                      </summary>
                                      <div className="mt-3 space-y-3">
                                        {entry.agentBehaviors.length > 0 && (
                                          <div className="space-y-2">
                                            {entry.agentBehaviors.map((ab) => (
                                              <AgentBehaviorExpandable key={ab.agentId} ab={ab} />
                                            ))}
                                          </div>
                                        )}
                                      </div>
                                    </details>
                                  ))}
                                </div>
                              </div>
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  </div>
                </div>
              </div>
              )}

              {activeTab === "evolution" &&
                (evolutionRunning || evolutionGraph != null || evolutionEntries.length > 0 || steps.simulate.status === "loading" ? (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between gap-3">
                      <div className="space-y-1">
                        <h2 className="text-lg font-semibold flex items-center gap-2">
                          <Network className="w-5 h-5 text-emerald-500" />
                          实时图谱演化
                        </h2>
                        <div className="text-xs text-muted-foreground">
                          先展示初始化图谱，再按第 1 轮、第 2 轮持续刷新；当前仿真模式为 {MODE_OPTIONS.find((opt) => opt.value === simMode)?.label}。
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center gap-2 justify-end">
                        {steps.simulate.status === "done" && (
                          <Button
                            type="button"
                            size="sm"
                            onClick={handleCreateReport}
                            className="h-8 bg-emerald-600 text-white hover:bg-emerald-500"
                          >
                            <BarChart3 className="w-4 h-4" />
                            生成报告
                          </Button>
                        )}
                        <Badge variant="outline" className="text-[11px]">
                          初始化图谱已加载
                        </Badge>
                        <Badge className="bg-emerald-500/20 text-emerald-400 border-0">
                          {evolutionRunning || steps.simulate.status === "loading" ? "运行中" : "已完成"} · {evolutionCurrentRound === 0 ? "初始化阶段" : `第 ${evolutionCurrentRound ?? "—"} 轮`}
                        </Badge>
                      </div>
                    </div>

                    {steps.simulate.status === "loading" && evolutionGraph == null && evolutionEntries.length === 0 && (
                      <div className="flex items-center gap-2 text-sm text-muted-foreground rounded-lg border border-border bg-muted/30 px-4 py-3">
                        <Loader2 className="w-4 h-4 animate-spin text-emerald-500" />
                        {steps.simulate.message || "正在准备仿真或拉取第一轮图谱…"}
                      </div>
                    )}

                    <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.3fr)_minmax(380px,480px)] gap-6">
                      <div className="min-w-0">
                        <div className="h-[640px]">
                          <Suspense fallback={<GraphViewFallback />}>
                            <GraphView graph={evolutionGraph} onTapNode={handleGraphTapNode} repaintKey={evoGraphRepaintKey} />
                          </Suspense>
                        </div>
                      </div>

                      <div className="min-w-0">
                        <div className="flex items-center justify-between gap-3 mb-3">
                          <div className="text-sm font-semibold flex items-center gap-2">
                            <Bot className="w-4 h-4 text-emerald-500" />
                            过程面板
                          </div>
                          <div className="text-xs text-muted-foreground font-mono">
                            {evolutionEntries.length} 轮
                          </div>
                        </div>

                        <div className="h-[640px] overflow-y-auto pr-1">
                          {evolutionEntries.length === 0 ? (
                            <div className="text-xs text-muted-foreground py-10 text-center">
                              等待第一轮图谱与 agent 行为生成...
                            </div>
                          ) : (
                            <div className="space-y-2">
                              {evolutionEntries.map((entry) => (
                                <details
                                  key={entry.round_no}
                                  open={entry.round_no === evolutionCurrentRound}
                                  className={cn(
                                    "rounded-xl border bg-card p-3",
                                    entry.round_no === evolutionCurrentRound ? "border-emerald-500/40" : "border-border",
                                  )}
                                >
                                  <summary className="cursor-pointer flex items-center justify-between gap-3">
                                    <span className="font-mono text-sm">{entry.kind === "initial" ? (entry.title || "初始化图谱") : `Round ${entry.round_no}`}</span>
                                    <span className="text-xs text-muted-foreground">
                                      {entry.kind === "initial"
                                        ? "基线世界状态"
                                        : `${entry.events.length} 事件 · +${entry.nodesAdded.length} 节点 · +${entry.edgesAdded.length} 关系`}
                                    </span>
                                  </summary>

                                  <div className="mt-3 space-y-3">
                                    {entry.summary && (
                                      <div className="rounded-lg border border-border/80 bg-muted/30 px-3 py-2 text-xs text-muted-foreground leading-relaxed">
                                        {entry.summary}
                                      </div>
                                    )}

                                    {entry.events.length > 0 && (
                                      <div>
                                        <div className="text-xs uppercase tracking-wider text-muted-foreground mb-2">
                                          事件
                                        </div>
                                        <div className="space-y-2">
                                          {entry.events.map((ev) => (
                                            <Card key={ev.id}>
                                              <CardContent className="p-3">
                                                <div className="flex items-start justify-between gap-3">
                                                  <div className="min-w-0">
                                                    <div className="text-sm font-medium">{ev.title}</div>
                                                    {ev.description && (
                                                      <div className="text-xs text-muted-foreground mt-1">
                                                        {ev.description}
                                                      </div>
                                                    )}
                                                  </div>
                                                  {ev.importance_score != null && (
                                                    <span className="text-[10px] text-muted-foreground font-mono shrink-0">
                                                      {pct(ev.importance_score)}
                                                    </span>
                                                  )}
                                                </div>
                                              </CardContent>
                                            </Card>
                                          ))}
                                        </div>
                                      </div>
                                    )}

                                    {entry.agentBehaviors.length > 0 && (
                                      <div>
                                        <div className="text-xs uppercase tracking-wider text-muted-foreground mb-2">
                                          Agent（按轮次展开 · 行为 / 认知 / 全文）
                                        </div>
                                        <div className="space-y-2">
                                          {entry.agentBehaviors.map((ab) => (
                                            <AgentBehaviorExpandable key={ab.agentId} ab={ab} />
                                          ))}
                                        </div>
                                      </div>
                                    )}

                                    {(entry.nodesAdded.length > 0 || entry.edgesAdded.length > 0) && (
                                      <div>
                                        <div className="text-xs uppercase tracking-wider text-muted-foreground mb-2">
                                          新增图谱
                                        </div>
                                        <details open>
                                          <summary className="cursor-pointer text-xs text-muted-foreground">
                                            节点 {entry.nodesAdded.length} / 关系 {entry.edgesAdded.length}
                                          </summary>
                                          <div className="mt-2 space-y-2">
                                            {entry.nodesAdded.length > 0 && (
                                                <div className="space-y-1">
                                                  <div className="text-[11px] text-muted-foreground">节点（最多显示 30 个）</div>
                                                  {entry.nodesAdded.slice(0, 30).map((n) => (
                                                    <div
                                                      key={n.id}
                                                      className="text-[11px] text-muted-foreground flex items-center gap-2"
                                                    >
                                                      <Badge variant="outline" className="text-[10px] px-1.5 py-0 h-5 shrink-0">
                                                        {truncateText(n.type, 12)}
                                                      </Badge>
                                                      <span className="truncate">{truncateText(n.label || n.id, 30)}</span>
                                                      <span className="font-mono text-[10px] text-muted-foreground/70">{truncateMiddle(n.id, 6, 4)}</span>
                                                    </div>
                                                  ))}
                                                {entry.nodesAdded.length > 30 && (
                                                  <div className="text-xs text-muted-foreground">
                                                    ...已省略 {entry.nodesAdded.length - 30} 个节点
                                                  </div>
                                                )}
                                              </div>
                                            )}

                                            {entry.edgesAdded.length > 0 && (
                                              <div className="space-y-1">
                                                <div className="text-[11px] text-muted-foreground">关系（最多显示 30 条）</div>
                                                {entry.edgesAdded.slice(0, 30).map((e) => (
                                                  <div
                                                    key={e.id}
                                                    className="text-[11px] text-muted-foreground flex items-center gap-2"
                                                  >
                                                    <Badge variant="outline" className="text-[10px] px-1.5 py-0 h-5 shrink-0">
                                                      {truncateText(e.type, 16)}
                                                    </Badge>
                                                    <span className="truncate">
                                                      {formatEdgeDisplay(e, graphNodeLabelById)}
                                                    </span>
                                                  </div>
                                                ))}
                                                {entry.edgesAdded.length > 30 && (
                                                  <div className="text-xs text-muted-foreground">
                                                    ...已省略 {entry.edgesAdded.length - 30} 条关系
                                                  </div>
                                                )}
                                              </div>
                                            )}
                                          </div>
                                        </details>
                                      </div>
                                    )}
                                  </div>
                                </details>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="rounded-xl border border-dashed border-border bg-muted/20 px-6 py-16 text-center text-sm text-muted-foreground">
                    在「角色管理」中配置论述与轮数并点击「开始模拟」，将自动进入本页展示左侧图谱迭代与右侧 Agent 过程。
                  </div>
                ))}

              {activeTab === "reports" && (
                <>
                <div className="flex items-center justify-between gap-3 mb-4">
                  <div className="space-y-1">
                    <h2 className="text-lg font-semibold flex items-center gap-2">
                      <BarChart3 className="w-5 h-5 text-emerald-500" />
                      报告
                    </h2>
                    <div className="text-xs text-muted-foreground">
                      可选简版或详版。简版使用单次 LLM 生成，详版会按 section 分段生成并控制每段长度。
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-28">
                      <Select value={reportType} onValueChange={(v) => setReportType(v as "simple" | "detailed")}>
                        <SelectTrigger className="h-8 text-xs">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {REPORT_TYPE_OPTIONS.map((opt) => (
                            <SelectItem key={opt.value} value={opt.value}>
                              {opt.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="w-32">
                      <Select value={reportMode} onValueChange={(v) => setReportMode(v as LLMMode)}>
                        <SelectTrigger className="h-8 text-xs">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {MODE_OPTIONS.map((opt) => (
                            <SelectItem key={opt.value} value={opt.value}>
                              {opt.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <Badge variant="secondary" className="text-[10px]">{reports.length} 条</Badge>
                  </div>
                </div>

                <div className="grid grid-cols-1 xl:grid-cols-[minmax(320px,420px)_minmax(0,1fr)] gap-6">
                  {/* Left: reports list + preview */}
                  <div className="min-w-0 h-[720px] overflow-hidden rounded-xl border border-border bg-card">
                    <div className="px-4 py-3 border-b border-border flex items-center justify-between gap-3">
                      <div className="text-sm font-semibold">报告列表</div>
                      <div className="text-[11px] text-muted-foreground">
                        {selectedReportId ? "已选择" : "请选择一份报告"}
                      </div>
                    </div>
                    <div className="h-full grid grid-rows-[260px_minmax(0,1fr)] min-h-0">
                      <div className="min-h-0 overflow-hidden border-b border-border">
                        <ScrollArea className="h-full pr-2">
                          <div className="p-3 space-y-2">
                            {reports.map((r) => {
                              const active = selectedReportId === r.id;
                              return (
                                <button
                                  key={r.id}
                                  onClick={() => {
                                    setSelectedReportId(r.id);
                                    setChatAnswer(null);
                                    setChatCitations([]);
                                    setChatHistory([]);
                                  }}
                                  className={[
                                    "w-full text-left rounded-lg border px-3 py-2 transition-colors",
                                    active ? "border-emerald-500/40 bg-emerald-500/5" : "border-border hover:bg-secondary",
                                  ].join(" ")}
                                >
                                  <div className="flex items-start justify-between gap-2">
                                    <div className="min-w-0">
                                      <div className="text-xs font-medium truncate">{r.title || r.report_type}</div>
                                      <div className="text-[10px] text-muted-foreground mt-0.5 flex flex-wrap items-center gap-1.5">
                                        <span>{formatDate(r.created_at)}</span>
                                        <span>·</span>
                                        <span>{r.report_type === "simple" ? "简版" : "详版"}</span>
                                        <span>·</span>
                                        <span>{getReportSourceMeta(r).label}</span>
                                      </div>
                                    </div>
                                    <div className="flex flex-col items-end gap-1 shrink-0">
                                      <Badge variant={r.status === "completed" ? "default" : "secondary"} className="text-[10px] shrink-0">
                                        {r.status}
                                      </Badge>
                                      <Badge variant="outline" className={cn("text-[10px] shrink-0", getReportSourceMeta(r).className)}>
                                        {getReportSourceMeta(r).short}
                                      </Badge>
                                    </div>
                                  </div>
                                </button>
                              );
                            })}
                            {reports.length === 0 && (
                              <div className="text-xs text-muted-foreground text-center py-10">暂无报告</div>
                            )}
                          </div>
                        </ScrollArea>
                      </div>

                      <div className="min-h-0 overflow-hidden flex flex-col">
                        <div className="shrink-0 px-4 py-3 border-b border-border flex items-center justify-between gap-2">
                          <div className="text-sm font-semibold">内容预览</div>
                          {selectedReportId && (
                            <div className="flex items-center gap-2">
                              <Button size="sm" variant="outline" onClick={() => handleDownloadReport(selectedReportId, "md")}>下载 md</Button>
                              <Button size="sm" variant="outline" onClick={() => handleDownloadReport(selectedReportId, "json")}>下载 json</Button>
                              <Button size="sm" variant="outline" onClick={() => handleDownloadReport(selectedReportId, "pdf")}>下载 pdf</Button>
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
                                  <div className="text-sm font-semibold">
                                    {selectedReport?.title || selectedReport?.report_type || "报告"}
                                  </div>
                                  <Badge variant="outline" className={cn("text-[10px]", getReportSourceMeta(selectedReport).className)}>
                                    {getReportSourceMeta(selectedReport).label}
                                  </Badge>
                                  <Badge variant="secondary" className="text-[10px]">
                                    {selectedReport?.report_type === "simple" ? "简版" : "详版"}
                                  </Badge>
                                  <Badge variant="secondary" className="text-[10px]">
                                    模式 {reportMode}
                                  </Badge>
                                </div>
                                <div className="rounded-lg border border-border/80 bg-muted/30 px-3 py-2 text-[11px] text-muted-foreground leading-relaxed">
                                  {REPORT_TYPE_OPTIONS.find((opt) => opt.value === selectedReport?.report_type)?.hint} {getReportSourceMeta(selectedReport).description}
                                </div>
                                <div className="rounded-lg border border-border bg-background p-3 text-foreground/90">
                                  {selectedReport?.markdown_content ? (
                                    <Suspense fallback={<MarkdownFallback className="text-xs" />}>
                                      <ChatMarkdown
                                        className="text-xs"
                                        text={selectedReport.markdown_content.slice(0, 4000)}
                                      />
                                    </Suspense>
                                  ) : (
                                    <div className="text-xs text-muted-foreground">（该报告暂无 md 内容，可下载 json 查看完整结构）</div>
                                  )}
                                </div>
                                <div className="text-[11px] text-muted-foreground">
                                  预览仅展示前 4000 字符。
                                </div>
                              </div>
                            )}
                          </div>
                        </ScrollArea>
                      </div>
                    </div>
                  </div>

                  {/* Right: chat */}
                  <div className="min-w-0 h-[720px] overflow-hidden rounded-xl border border-border bg-card flex flex-col">
                    <div className="px-4 py-3 border-b border-border flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <div className="text-sm font-semibold">报告问答</div>
                        <div className="text-[11px] text-muted-foreground truncate">
                          {selectedReportId
                            ? `基于：${reports.find((x) => x.id === selectedReportId)?.title || reports.find((x) => x.id === selectedReportId)?.report_type || selectedReportId}`
                            : "请选择左侧报告开始对话"}
                        </div>
                      </div>
                      {selectedReportId && (
                        <div className="flex items-center gap-2">
                          <div className="w-28">
                            <Select value={chatMode} onValueChange={(v) => setChatMode(v as LLMMode)}>
                              <SelectTrigger className="h-8 text-xs">
                                <SelectValue />
                              </SelectTrigger>
                              <SelectContent>
                                {MODE_OPTIONS.map((opt) => (
                                  <SelectItem key={opt.value} value={opt.value}>
                                    {opt.label}
                                  </SelectItem>
                                ))}
                              </SelectContent>
                            </Select>
                          </div>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => { setChatHistory([]); setChatAnswer(null); setChatCitations([]); }}
                          >
                            清空对话
                          </Button>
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
                                <div
                                  key={m.id}
                                  className={[
                                    "flex",
                                    m.role === "user" ? "justify-end" : "justify-start",
                                  ].join(" ")}
                                >
                                  <div
                                    className={[
                                      "max-w-[85%] rounded-2xl px-3 py-2 leading-relaxed",
                                      m.role === "user"
                                        ? "bg-emerald-600 text-white text-sm"
                                        : "bg-secondary text-foreground border border-border/60",
                                    ].join(" ")}
                                  >
                                    {m.role === "user" ? (
                                      <div className="whitespace-pre-wrap text-sm">{m.content}</div>
                                    ) : !m.content && chatLoading ? (
                                      <div className="text-xs text-muted-foreground flex items-center gap-2">
                                        <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
                                        正在流式输出…
                                      </div>
                                    ) : (
                                      <Suspense fallback={<MarkdownFallback />}>
                                        <ChatMarkdown text={m.content} />
                                      </Suspense>
                                    )}
                                  </div>
                                </div>
                              ))}

                              {chatCitations.length > 0 && (
                                <details className="mt-2">
                                  <summary className="text-xs text-muted-foreground cursor-pointer">
                                    引用来源（{chatCitations.length}）
                                  </summary>
                                  <pre className="mt-2 text-[11px] text-muted-foreground whitespace-pre-wrap font-mono max-h-64 overflow-y-auto">
                                    {safeJson(chatCitations)}
                                  </pre>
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
                          value={chatMessage}
                          onChange={(e) => setChatMessage(e.target.value)}
                          placeholder={selectedReportId ? "输入问题…" : "请选择报告后输入…"}
                          disabled={chatLoading || !selectedReportId}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" && !e.shiftKey) {
                              e.preventDefault();
                              void handleSendReportChat();
                            }
                          }}
                        />
                        <Button
                          className="h-[44px] rounded-xl"
                          onClick={handleSendReportChat}
                          disabled={chatLoading || !selectedReportId || !chatMessage.trim()}
                        >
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
              )}
            </div>
          </div>
        </Tabs>
      </div>
    </div>

    {/* 提升为 Agent 弹窗 */}
    {promoteOpen && promoteNode && (
      <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
        <div className="w-full max-w-md rounded-xl border border-border bg-card shadow-lg p-5">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold">提升为 Agent</h3>
              <div className="text-xs text-muted-foreground mt-1">
                节点：{promoteNode.label || "—"}（{promoteNode.id.slice(0, 8)}）
              </div>
            </div>
            <button
              className="text-muted-foreground hover:text-foreground text-sm"
              onClick={() => { setPromoteOpen(false); setPromoteNode(null); }}
              disabled={promoting}
            >
              关闭
            </button>
          </div>

          <div className="mt-4 space-y-2">
            <div className="text-xs text-muted-foreground">role_type（将来在 agent 决策与汇总中展示/区分）</div>
            <input
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground outline-none focus:ring-2 focus:ring-emerald-500/40"
              value={promoteRoleType}
              onChange={(e) => setPromoteRoleType(e.target.value)}
              placeholder="agent"
              disabled={promoting}
            />
            <div className="text-[11px] text-muted-foreground pt-1">
              例如：`agent`、`witness`、`investigator`。如果你不确定，直接使用默认即可。
            </div>
          </div>

          <div className="mt-5 flex items-center gap-2 justify-end">
            <button
              className="px-3 py-2 rounded-md text-sm text-muted-foreground hover:text-foreground hover:bg-secondary transition-colors"
              onClick={() => { setPromoteOpen(false); setPromoteNode(null); }}
              disabled={promoting}
            >
              取消
            </button>
            <button
              className="px-3 py-2 rounded-md text-sm text-white bg-emerald-600 hover:bg-emerald-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
              onClick={handleConfirmPromote}
              disabled={promoting}
            >
              {promoting ? "提升中..." : "确认提升"}
            </button>
          </div>
        </div>
      </div>
    )}
    </>
  );
}

function GraphViewFallback({ compact = false }: { compact?: boolean }) {
  return (
    <div className={cn(
      "flex items-center justify-center rounded-xl border border-dashed border-border bg-muted/20 text-xs text-muted-foreground",
      compact ? "h-[320px]" : "h-[420px]",
    )}>
      图谱加载中...
    </div>
  );
}

function MarkdownFallback({ className }: { className?: string }) {
  return <div className={cn("text-sm text-muted-foreground", className)}>Markdown 渲染中...</div>;
}

function StatCard({ label, value }: { label: string; value: number }) {
  return (
    <Card>
      <CardContent className="p-3 text-center">
        <div className="text-2xl font-semibold font-mono">{value}</div>
        <div className="text-[11px] text-muted-foreground mt-0.5">{label}</div>
      </CardContent>
    </Card>
  );
}

function pickFirstText(obj: unknown, keys: string[]): string | null {
  const record = asRecord(obj);
  if (!record) return null;
  for (const k of keys) {
    const v = record[k];
    if (typeof v === "string" && v.trim()) return v.trim();
  }
  return null;
}

function safeJson(val: unknown): string {
  try {
    if (typeof val === "string") return val;
    return JSON.stringify(val, null, 2);
  } catch {
    return String(val);
  }
}

function getReportSourceMethod(report: ReportItem | null | undefined): string {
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

function getReportSourceMeta(report: ReportItem | null | undefined) {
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

function formatEdgeDisplay(edge: GraphEdge, labelMap: Record<string, string>) {
  const sourceLabel = truncateText(labelMap[String(edge.source)] || String(edge.source), 14);
  const targetLabel = truncateText(labelMap[String(edge.target)] || String(edge.target), 14);
  const edgeLabel = truncateText(edge.type, 16);
  return `${sourceLabel} → ${targetLabel} · ${edgeLabel}`;
}

function buildDialogueText(transcript: unknown): string {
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

function buildAgentRoundText(agentId: string, meta: AgentItem | undefined, agentState: unknown, cognitionLog: unknown): string {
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

    if (obsText) {
      lines.push(`- observation_summary: ${obsText}`);
    }
    if (beliefText) {
      lines.push(`- belief_updates: ${beliefText}`);
    }

    lines.push(`- final_decision: ${decisionText ?? "—"}`);

    if (Array.isArray(reflectionNotes) && reflectionNotes.length > 0) {
      lines.push(`- reflection_notes: ${reflectionNotes.slice(0, 3).join(" | ")}${reflectionNotes.length > 3 ? " | ..." : ""}`);
    }

    lines.push("- dialogue_transcript:");
    lines.push(buildDialogueText(dialogueTranscript));
  }

  return lines.join("\n");
}

function formatAgentBehaviorBlock(agentId: string, meta: AgentItem | undefined, agentState: unknown): string {
  const role = meta?.role_type ?? "agent";
  const header = `【${role}】AgentId：${agentId}`;
  const agentStateRecord = asRecord(agentState);
  if (!agentStateRecord) {
    return `${header}\n本轮快照中暂无决策状态。`;
  }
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

function formatAgentCognitionBlock(agentId: string, cognitionLog: unknown): string {
  const cognitionLogRecord = asRecord(cognitionLog);
  if (!cognitionLogRecord) {
    return `AgentId：${agentId}\n本轮暂无认知与对话日志。`;
  }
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

function mapRoundAgentBehaviors(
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

function AgentBehaviorExpandable({ ab }: { ab: EvolutionAgentBehavior }) {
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
