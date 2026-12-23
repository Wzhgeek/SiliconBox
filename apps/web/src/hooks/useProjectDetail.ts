import { useEffect, useMemo, useState, useCallback, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, type GraphData, type SimulationDetailResponse, type SimulationRun, type LLMMode } from "@/lib/api";
import { formatApiError, toastApiError } from "@/lib/errors";
import { confirm as confirmDialog } from "@/lib/confirm";
import { graphSnapshotToGraphData } from "@/lib/api";
import { useProject, useDocuments, useEntities, useAgents, useGraph, useTimeline, useSimulationRuns, useReports } from "./queries/useProject";
import type { StepKey, StepState, EvolutionEntry } from "@/components/project/constants";
import { stepEngineFromProvider, parseStepInt } from "@/components/project/constants";
import { inferLastCompletedRoundNo, mapRoundAgentBehaviors, getObjectArrayField, buildEntityNameMap } from "@/components/project/utils";

export interface AgentFormState {
  role_type: string;
  status: string;
  role_directive: string;
  narrative_summary: string;
  goals: string;
  beliefs: string;
  traits: string;
  actions: string;
  hidden_facts: string;
  is_perpetrator: boolean;
}

const DEFAULT_AGENT_FORM: AgentFormState = {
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
};

export function useProjectDetail(pid: string) {
  const queryClient = useQueryClient();

  /* ── UI State (activeTab 先声明，下面的 Query 需要基于它做按需加载) ── */
  const [activeTab, setActiveTab] = useState("overview");

  /* ── React Query hooks ──
   * 首屏分层加载：只有真正重量级（可能数百节点 / 长 Markdown）的 query 才按需激活。
   *   - project/documents/entities/agents/timeline/simulationRuns：StepPanel + OverviewTab
   *     的 StatCard 全部依赖这些数据做状态推断，保持常开。
   *   - graph：节点 + 边 JSON，大项目可能较大，仅在 graph/evolution/agents Tab 激活时拉。
   *   - reports：report_json 可能是长 Markdown，仅在 reports Tab 激活时拉。
   *   一旦激活过，React Query 缓存会保留，后续切回 Tab 不会重复请求。
   */
  const needGraph = activeTab === "graph" || activeTab === "evolution" || activeTab === "agents";
  const needReports = activeTab === "reports";

  const { data: project } = useProject(pid);
  const { data: documents = [] } = useDocuments(pid);
  const { data: entities = [] } = useEntities(pid);
  const { data: agents = [] } = useAgents(pid);
  const { data: _graph } = useGraph(pid, needGraph);
  const graph = _graph ?? null;
  const { data: timeline = [] } = useTimeline(pid);
  const { data: simulationRuns = [] } = useSimulationRuns(pid);
  const { data: reports = [] } = useReports(pid, needReports);

  /* ── UI State（activeTab 已在顶部声明，此处不再重复） ── */
  const [simulation, setSimulation] = useState<SimulationDetailResponse | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [selectedRound, setSelectedRound] = useState<number | null>(null);
  const [simRoundsInput, setSimRoundsInput] = useState("2");
  const [simNarrative, setSimNarrative] = useState("");
  const [extractMaxEntities, setExtractMaxEntities] = useState("20");
  const [extractMaxRelationships, setExtractMaxRelationships] = useState("20");
  const [agentInitCountInput, setAgentInitCountInput] = useState("8");
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [agentForm, setAgentForm] = useState<AgentFormState>(DEFAULT_AGENT_FORM);
  const [agentSaving, setAgentSaving] = useState(false);
  const [historyEditingId, setHistoryEditingId] = useState<string | null>(null);
  const [historyEditingName, setHistoryEditingName] = useState("");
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
  const [promoteOpen, setPromoteOpen] = useState(false);
  const [promoteNode, setPromoteNode] = useState<{ id: string; type: string; label: string } | null>(null);
  const [promoteRoleType, setPromoteRoleType] = useState("agent");
  const [promoting, setPromoting] = useState(false);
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
  const [evolutionGraph, setEvolutionGraph] = useState<GraphData | null>(null);
  const [evolutionEntries, setEvolutionEntries] = useState<EvolutionEntry[]>([]);
  const [evolutionRunning, setEvolutionRunning] = useState(false);
  const [evolutionCurrentRound, setEvolutionCurrentRound] = useState<number | null>(null);
  const aliveRef = useRef(true);
  const lastEvoHydrateKeyRef = useRef<string>("");
  const tabBodyScrollRef = useRef<HTMLDivElement | null>(null);
  const [evoGraphRepaintKey, setEvoGraphRepaintKey] = useState(0);

  /**
   * SSE 流的 AbortController：
   * - 组件卸载 / 项目切换 / 重复点击时，主动关闭底层 fetch 连接，
   *   避免后台仿真 / 报告问答流残留占用连接。
   * - 交由 useEffect cleanup 统一收尾。
   */
  const simAbortRef = useRef<AbortController | null>(null);
  const chatAbortRef = useRef<AbortController | null>(null);

  const upStep = useCallback((k: StepKey, s: Partial<StepState>) =>
    setSteps((p) => ({ ...p, [k]: { ...p[k], ...s } })), []);

  /* ── Effects ── */
  useEffect(() => {
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      simAbortRef.current?.abort();
      chatAbortRef.current?.abort();
      simAbortRef.current = null;
      chatAbortRef.current = null;
    };
  }, []);

  // 切换项目 (pid 变化) 时也主动关闭旧项目未完成的 SSE 连接
  useEffect(() => {
    return () => {
      simAbortRef.current?.abort();
      chatAbortRef.current?.abort();
    };
  }, [pid]);

  useEffect(() => {
    if (documents.length > 0) upStep("import", { status: "done", message: `${documents.length} 份材料`, engine: "local" });
  }, [documents, upStep]);

  useEffect(() => {
    if (entities.length > 0) upStep("extract", { status: "done", message: `${entities.length} 实体` });
  }, [entities, upStep]);

  useEffect(() => {
    if (agents.length > 0) upStep("agents", { status: "done", message: `${agents.length} 角色` });
  }, [agents, upStep]);

  useEffect(() => {
    if (simulationRuns.length > 0) upStep("simulate", { status: "done", message: `${simulationRuns.length} 次运行` });
  }, [simulationRuns, upStep]);

  useEffect(() => {
    if (activeTab !== "evolution") return;
    setEvoGraphRepaintKey((k) => k + 1);
  }, [activeTab]);

  useEffect(() => {
    const el = tabBodyScrollRef.current;
    if (!el) return;
    el.scrollTop = 0;
  }, [activeTab]);

  const entityNameById = useMemo(() => buildEntityNameMap(entities), [entities]);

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
    const p = (selectedAgent.persona_json ?? {}) as Record<string, unknown>;
    const pt = (p.private_truth ?? {}) as Record<string, unknown>;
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

  /* ── Handlers ── */

  const handleImportDemo = useCallback(async () => {
    upStep("import", { status: "loading", message: "正在导入示例..." });
    try {
      if (project?.scenario_type !== "case_reasoning") {
        throw new Error("仅保留案件推理示例材料；其他场景不提供示例/模拟材料导入。");
      }
      await api.importDemo(pid);
      const d = await api.listDocuments(pid);
      queryClient.setQueryData(["documents", pid], d);
      upStep("import", { status: "done", message: `${d.length} 份材料`, engine: "local" });
    } catch (e) { upStep("import", { status: "error", message: formatApiError(e, "导入失败") }); }
  }, [pid, project, queryClient, upStep]);

  const handleExtract = useCallback(async () => {
    upStep("extract", { status: "loading", message: "正在流式抽取…" });
    setActiveTab("graph");
    queryClient.setQueryData(["timeline", pid], []);
    queryClient.setQueryData(["graph", pid], { nodes: [], edges: [], stats: { node_count: 0, edge_count: 0 }, metadata: { extract_preview: true } });
    try {
      const maxE = parseStepInt(extractMaxEntities, 20, 1, 500);
      const maxR = parseStepInt(extractMaxRelationships, 20, 1, 2000);
      let streamError: string | null = null;
      /** 逐个累积增量推送的 node/edge，实现逐节点动画效果。进度直接渲染到 upStep message 中，无需额外变量缓存。 */
      await api.extractStream(pid, { max_entities: maxE, max_relationships: maxR }, (ev) => {
        if (ev.type === "node_added") {
          queryClient.setQueryData<GraphData>(["graph", pid], (prev) => {
            const base = prev ?? { nodes: [], edges: [], stats: { node_count: 0, edge_count: 0 } };
            return { ...base, nodes: [...base.nodes, ev.node], stats: { ...base.stats, node_count: (base.nodes?.length ?? 0) + 1 } };
          });
        } else if (ev.type === "edge_added") {
          queryClient.setQueryData<GraphData>(["graph", pid], (prev) => {
            const base = prev ?? { nodes: [], edges: [], stats: { node_count: 0, edge_count: 0 } };
            return { ...base, edges: [...base.edges, ev.edge], stats: { ...base.stats, edge_count: (base.edges?.length ?? 0) + 1 } };
          });
        } else if (ev.type === "batch_complete") {
          upStep("extract", { status: "loading", message: `构建图谱：批次 ${ev.batch_index}/${ev.total_batches}（+${ev.nodes_added} 节点 · +${ev.edges_added} 关系）` });
        } else if (ev.type === "error") {
          streamError = ev.message;
        } else if (ev.type === "done") {
          const eng = stepEngineFromProvider(ev.provider);
          upStep("extract", { status: "done", message: `${ev.entity_count} 实体 · ${ev.relationship_count} 关系`, ...(eng ? { engine: eng } : {}) });
        }
      });
      if (streamError) throw new Error(streamError);
      const [e, g, t] = await Promise.all([api.listEntities(pid), api.getGraph(pid), api.getTimeline(pid)]);
      queryClient.setQueryData(["entities", pid], e);
      queryClient.setQueryData(["graph", pid], g);
      queryClient.setQueryData(["timeline", pid], t);
    } catch (e) {
      upStep("extract", { status: "error", message: formatApiError(e, "抽取失败") });
    }
  }, [pid, extractMaxEntities, extractMaxRelationships, queryClient, upStep]);

  const handleInitAgents = useCallback(() => {
    upStep("agents", { status: "loading", message: "正在初始化角色..." });
    void (async () => {
      try {
        const maxA = parseStepInt(agentInitCountInput, 8, 1, 64);
        const r = await api.initAgents(pid, { mode: simMode, max_agents: maxA });
        const aeng = stepEngineFromProvider(r.provider);
        upStep("agents", { status: "done", message: `${r.agent_count} 角色`, ...(aeng ? { engine: aeng } : {}) });
        const a = await api.listAgents(pid);
        queryClient.setQueryData(["agents", pid], a);
        setActiveTab("agents");
      } catch (e) {
        /* 从 "API 400: {\"detail\":\"xxx\"}" 中提取用户可读的消息 */
        const raw = String(e);
        const detailMatch = raw.match(/"detail"\s*:\s*"([^"]+)"/);
        const friendly = detailMatch ? detailMatch[1] : raw;
        const suggestions: string[] = [];
        if (friendly.includes("no extracted entities") || friendly.includes("run extract first")) {
          suggestions.push("请先在「概览」页签完成图谱抽取");
        } else if (friendly.includes("llm_failed") || friendly.includes("connectivity")) {
          suggestions.push("请检查 LLM 配置是否可用（设置 → LLM 配置）");
        }
        const msg = suggestions.length > 0 ? `${friendly}（${suggestions.join("；")}）` : friendly;
        upStep("agents", { status: "error", message: msg });
      }
    })();
  }, [pid, agentInitCountInput, simMode, queryClient, upStep]);

  const refreshAgentsAndGraph = useCallback(async () => {
    try {
      const a = await api.listAgents(pid);
      queryClient.setQueryData(["agents", pid], a);
      if (a.length > 0) {
        upStep("agents", { status: "done", message: `已提升 ${a.length} 个角色`, engine: "local" });
      } else {
        upStep("agents", { status: "idle", message: "尚未提升 Agent（请点击 person 节点）" });
      }
    } catch { /* ignore */ }
    try {
      const g = await api.getGraph(pid);
      queryClient.setQueryData(["graph", pid], g);
    } catch { /* ignore */ }
  }, [pid, queryClient, upStep]);

  const handleGraphTapNode = useCallback((node: { id: string; type: string; label: string }) => {
    if (node.type && node.type !== "person") return;
    setPromoteNode({ id: node.id, type: node.type, label: node.label });
    setPromoteRoleType("agent");
    setPromoteOpen(true);
  }, []);

  const handleConfirmPromote = useCallback(async () => {
    if (!promoteNode) return;
    const role = (promoteRoleType || "").trim();
    if (!role) return;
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
      toastApiError(e, "提升失败");
    } finally {
      setPromoting(false);
    }
  }, [promoteNode, promoteRoleType, agents, pid, refreshAgentsAndGraph]);

  const handleDownloadReport = useCallback(async (rid: string, format: string = "md") => {
    try {
      await api.downloadReport(pid, rid, format);
    } catch (e) {
      toastApiError(e, "下载失败");
    }
  }, [pid]);

  const handleSendReportChat = useCallback(async () => {
    if (!selectedReportId) return;
    const msg = chatMessage.trim();
    if (!msg) return;
    // 新消息的同时应该终止上一条还在流的请求（如存在）
    chatAbortRef.current?.abort();
    const ac = new AbortController();
    chatAbortRef.current = ac;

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
      await api.chatReportStream(
        pid,
        selectedReportId,
        { message: msg, mode: chatMode },
        (ev) => {
          if (ev.type === "token") {
            setChatHistory((h) => h.map((m) => (m.id === assistantId ? { ...m, content: m.content + ev.text } : m)));
          } else if (ev.type === "done") {
            setChatCitations(ev.citations || []);
          } else if (ev.type === "error") {
            setChatHistory((h) => h.map((m) => m.id === assistantId ? { ...m, content: m.content ? `${m.content}\n\n[错误] ${ev.message}` : ev.message } : m));
          }
        },
        ac.signal,
      );
    } catch (e) {
      // 主动 abort 不当作错误提示
      if (ac.signal.aborted) return;
      const err = formatApiError(e, "对话失败");
      setChatHistory((h) => h.map((m) => (m.id === assistantId ? { ...m, content: err } : m)));
    } finally {
      if (chatAbortRef.current === ac) chatAbortRef.current = null;
      setChatLoading(false);
    }
  }, [selectedReportId, chatMessage, chatMode, pid, chatMsgSeqRef]);

  const handleSaveAgentConfig = useCallback(async () => {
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
          hidden_facts: agentForm.hidden_facts.split("\n").map((x) => x.trim()).filter(Boolean),
        },
      };
      await api.updateAgent(pid, selectedAgent.id, {
        role_type: agentForm.role_type.trim(),
        status: agentForm.status,
        goals_json: agentForm.goals.split("\n").map((x) => x.trim()).filter(Boolean),
        beliefs_json: agentForm.beliefs.split("\n").map((x) => x.trim()).filter(Boolean),
        traits_json: agentForm.traits.split("\n").map((x) => x.trim()).filter(Boolean),
        action_space_json: agentForm.actions.split("\n").map((x) => x.trim()).filter(Boolean),
        persona_json,
      });
      queryClient.invalidateQueries({ queryKey: ["agents", pid] });
    } catch (e) {
      toastApiError(e, "保存角色配置失败");
    } finally {
      setAgentSaving(false);
    }
  }, [selectedAgent, agentForm, pid, queryClient]);

  const handleSimulate = useCallback(async () => {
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
      if (agents.length === 0) {
        upStep("agents", { status: "loading", message: "自动初始化角色（仿真前置）..." });
        try {
          const maxA = parseStepInt(agentInitCountInput, 8, 1, 64);
          const ir = await api.initAgents(pid, { mode: simMode, max_agents: maxA });
          const a = await api.listAgents(pid);
          queryClient.setQueryData(["agents", pid], a);
          agentsForSim = a;
          const ieng = stepEngineFromProvider(ir.provider);
          upStep("agents", { status: "done", message: `${a.length} 角色`, ...(ieng ? { engine: ieng } : {}) });
        } catch (e) {
          upStep("agents", { status: "error", message: formatApiError(e, "初始化角色失败") });
          throw e;
        }
      }

      const parsed = parseInt((simRoundsInput || "2").replace(/\D/g, "") || "2", 10);
      const rounds = Math.max(1, Number.isFinite(parsed) ? parsed : 2);
      const name = simNarrative.trim() || `模拟_${new Date().toLocaleString()}`;
      const initialGraph = graph ?? null;
      if (initialGraph) {
        setEvolutionGraph(initialGraph);
        setEvolutionEntries([{
          kind: "initial", title: "初始化图谱",
          summary: `已载入 ${initialGraph.stats?.node_count ?? initialGraph.nodes.length} 个节点与 ${initialGraph.stats?.edge_count ?? initialGraph.edges.length} 条关系，等待第 1 轮交互开始。`,
          round_no: 0, events: [], agentBehaviors: [], nodesAdded: [], edgesAdded: [],
        }]);
        setEvolutionCurrentRound(0);
      }

      const simEng = stepEngineFromProvider("llm");
      upStep("simulate", { status: "loading", message: "仿真进行中…", ...(simEng ? { engine: simEng } : {}) });

      setEvolutionRunning(true);
      setEvolutionEntries(initialGraph ? [{
        kind: "initial", title: "初始化图谱",
        summary: `已载入 ${initialGraph.stats?.node_count ?? initialGraph.nodes.length} 个节点与 ${initialGraph.stats?.edge_count ?? initialGraph.edges.length} 条关系，等待第 1 轮交互开始。`,
        round_no: 0, events: [], agentBehaviors: [], nodesAdded: [], edgesAdded: [],
      }] : []);
      setEvolutionGraph(initialGraph);
      setEvolutionCurrentRound(initialGraph ? 0 : null);
      setSelectedRound(null);
      setActiveTab("evolution");

      // 新起一条仿真时终止旧连接
      simAbortRef.current?.abort();
      const ac = new AbortController();
      simAbortRef.current = ac;

      const stream = api.streamSimulation(
        pid,
        { run_name: name, max_rounds: rounds, provider: "llm", mode: simMode },
        ac.signal,
      );

      let rid: string | null = null;
      let totalRounds = 0;
      let totalEvents = 0;
      let prevRoundGraph: GraphData | null = null;
      const entries: EvolutionEntry[] = initialGraph
        ? [{ kind: "initial", title: "初始化图谱",
            summary: `已载入 ${initialGraph.stats?.node_count ?? initialGraph.nodes.length} 个节点与 ${initialGraph.stats?.edge_count ?? initialGraph.edges.length} 条关系，等待第 1 轮交互开始。`,
            round_no: 0, events: [], agentBehaviors: [], nodesAdded: [], edgesAdded: [],
          }]
        : [];
      prevRoundGraph = initialGraph;

      for await (const event of stream) {
        if (ac.signal.aborted || !aliveRef.current) break;
        const eventType = (event._event_type || event.type) as string;

        if (eventType === "round_completed") {
          const roundNo = event.round_no as number;
          const state = (event.state || {}) as Record<string, unknown>;
          const graphData = graphSnapshotToGraphData(
            (state.graph_snapshot || {}) as Record<string, unknown>,
          );

          const prevNodeIds = new Set((prevRoundGraph?.nodes ?? []).map((n) => n.id));
          const prevEdgeIds = new Set((prevRoundGraph?.edges ?? []).map((e) => e.id));
          const nodesAdded = graphData.nodes.filter((n) => !prevNodeIds.has(n.id));
          const edgesAdded = graphData.edges.filter((e) => !prevEdgeIds.has(e.id));

          const agentStates = (state.agent_states ?? []) as Record<string, unknown>[];
          const cognitionLogs = (state.agent_cognition_logs ?? []) as Record<string, unknown>[];
          const agentBehaviors = mapRoundAgentBehaviors(agentsForSim, agentStates, cognitionLogs);
          const roundEvents = (event.events ?? []) as EvolutionEntry["events"];

          entries.push({ kind: "round", round_no: roundNo, events: roundEvents, agentBehaviors, nodesAdded, edgesAdded });
          prevRoundGraph = graphData;
          totalRounds = roundNo;

          setEvolutionGraph(graphData);
          setEvolutionCurrentRound(roundNo);
          setEvolutionEntries([...entries]);
          setSelectedRound(roundNo);
          upStep("simulate", { status: "loading", message: `仿真进行中... 当前轮 ${roundNo}`, ...(simEng ? { engine: simEng } : {}) });
        } else if (eventType === "simulation_result") {
          const result = (event.result || {}) as Record<string, unknown>;
          rid = (result.run_id as string) || null;
          totalEvents = (result.total_events as number) || 0;
          if (rid) setRunId(rid);
        } else if (eventType === "error") {
          throw new Error(event.detail ? String(event.detail) : String(event));
        }
      }

      if (!rid) throw new Error("仿真 SSE 流结束但未收到 run_id");

      const sim = await api.getSimulation(pid, rid);
      const finalRounds = inferLastCompletedRoundNo(sim);
      upStep("simulate", { status: "done", message: `${finalRounds || totalRounds} 轮 · ${sim.events.length || totalEvents} 事件`, ...(simEng ? { engine: simEng } : {}) });
      setSimulation(sim);
      try {
        const runs = await api.listSimulations(pid);
        queryClient.setQueryData(["simulationRuns", pid], runs as SimulationRun[]);
      } catch { /* ignore */ }
      try {
        await api.createReport(pid, { run_id: rid, title: reportType === "simple" ? "仿真简版总结" : "仿真模拟全过程总结", mode: reportMode, report_type: reportType });
        const reps = await api.listReports(pid);
        const sorted = [...reps].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
        queryClient.setQueryData(["reports", pid], sorted);
        setSelectedReportId(sorted[0]?.id ?? null);
        setChatAnswer(null);
        setChatCitations([]);
        setActiveTab("evolution");
        await api.listSimulations(pid).then((runs2) => queryClient.setQueryData(["simulationRuns", pid], runs2)).catch(() => {});
      } catch {
        setActiveTab("evolution");
      }
    } catch (e) {
      upStep("simulate", { status: "error", message: formatApiError(e, "仿真失败") });
    } finally {
      setEvolutionRunning(false);
    }
  }, [pid, agents, agentInitCountInput, simRoundsInput, simNarrative, graph, simMode, reportMode, reportType, queryClient, upStep]);

  const buildReplayEntries = useCallback(async (rid: string, detail: SimulationDetailResponse) => {
    const roundSet = new Set<number>();
    for (const s of detail.states) roundSet.add(s.round_no);
    for (const ev of detail.events) if (ev.round_no != null) roundSet.add(ev.round_no);
    const summaryByRound = new Map<number, string>();
    for (const summary of detail.round_summaries ?? []) {
      const roundNo = Number(summary.round_no);
      if (!Number.isFinite(roundNo)) continue;
      if (roundNo > 0) roundSet.add(roundNo);
      const narrative = typeof summary.narrative_summary === "string" ? summary.narrative_summary.trim() : "";
      if (narrative) summaryByRound.set(roundNo, narrative);
    }
    const rounds = Array.from(roundSet).filter((roundNo) => roundNo > 0).sort((a, b) => a - b);
    let prev: GraphData | null = null;
    const out: EvolutionEntry[] = [];
    const baseGraph = await api.getSimulationRoundGraph(pid, rid, 0).catch(() => null);
    if (baseGraph) {
      prev = baseGraph;
      out.push({
        kind: "initial",
        title: "初始化图谱",
        summary: `基线快照 · ${baseGraph.nodes.length} 个实体 / ${baseGraph.edges.length} 条关系`,
        round_no: 0,
        events: [],
        agentBehaviors: [],
        nodesAdded: baseGraph.nodes,
        edgesAdded: baseGraph.edges,
      });
    }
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
      out.push({
        kind: "round",
        round_no: rno,
        summary: summaryByRound.get(rno),
        events: roundEvents,
        agentBehaviors,
        nodesAdded,
        edgesAdded,
      });
      prev = rg;
    }
    return out;
  }, [pid, agents]);

  useEffect(() => {
    if (activeTab !== "evolution") return;
    if (evolutionGraph != null) return;
    if (!runId) return;
    const key = `${pid}:${runId}`;
    if (lastEvoHydrateKeyRef.current === key) return;
    let cancelled = false;
    void (async () => {
      try {
        const detail = await api.getSimulation(pid, runId);
        if (cancelled) return;
        setSimulation(detail);
        const targetRound = inferLastCompletedRoundNo(detail);
        if (targetRound <= 0) {
          const simGraph = await api.getSimulationGraph(pid, runId).catch(() => null);
          if (!cancelled) {
            if (!simGraph) {
              // Do not lock hydration key on failure; allow next render retry.
              lastEvoHydrateKeyRef.current = "";
              return;
            }
            setEvolutionGraph(simGraph);
            setEvolutionCurrentRound(0);
            lastEvoHydrateKeyRef.current = key;
          }
          return;
        }

        let entries: EvolutionEntry[] = [];
        try {
          entries = await buildReplayEntries(runId, detail);
        } catch {
          entries = [];
        }
        if (cancelled) return;
        setEvolutionEntries(entries);

        const lastNo = entries.length ? entries[entries.length - 1].round_no : targetRound;
        setEvolutionCurrentRound(lastNo);
        const roundGraph = await api.getSimulationRoundGraph(pid, runId, lastNo).catch(() => null);
        if (!cancelled) {
          let hydrated = roundGraph;
          if (!hydrated) {
            hydrated = await api.getSimulationGraph(pid, runId).catch(() => null);
          }
          if (!hydrated) {
            // Keep retryable state; don't mark key success without graph.
            lastEvoHydrateKeyRef.current = "";
            return;
          }
          setEvolutionGraph(hydrated);
          lastEvoHydrateKeyRef.current = key;
        }
      } catch {
        lastEvoHydrateKeyRef.current = "";
      }
    })();
    return () => { cancelled = true; };
  }, [activeTab, runId, evolutionGraph, pid, buildReplayEntries]);

  const scrollReplayToRound = useCallback((rno: number) => {
    const el = document.getElementById(`replay-round-${rno}`);
    if (el) el.scrollIntoView({ block: "start", behavior: "smooth" });
  }, []);

  const handleOpenHistoryRun = useCallback(async (rid: string) => {
    try {
      setSimView("view");
      setRunId(rid);
      const detail = await api.getSimulation(pid, rid);
      setSimulation(detail);
      setActiveTab("history");
      setReplayLoading(true);
      const entries = await buildReplayEntries(rid, detail);
      setReplayEntries(entries);
      const firstRound = entries.find((entry) => entry.kind === "round")?.round_no ?? null;
      setReplayRound(firstRound);
      setSelectedRound(firstRound);
      setReplayCurrentRound(firstRound);
      setReplayLoading(false);
    } catch (e) {
      setReplayLoading(false);
      upStep("simulate", { status: "error", message: formatApiError(e, "打开历史仿真失败") });
    }
  }, [pid, upStep, buildReplayEntries]);

  // When entering either evolution or history without a chosen run, select the
  // newest run automatically so the views immediately show replayable data.
  useEffect(() => {
    if (activeTab !== "evolution" && activeTab !== "history") return;
    if (simulationRuns.length === 0) return;
    if (evolutionRunning || steps.simulate.status === "loading") return;
    const firstId = String(simulationRuns[0].id);

    if (activeTab === "evolution") {
      if (evolutionGraph != null || evolutionEntries.length > 0) return;
      const currentExists = runId != null && simulationRuns.some((run) => String(run.id) === String(runId));
      if (!currentExists) setRunId(firstId);
      return;
    }

    if (!simulation) {
      const currentExists = runId != null && simulationRuns.some((run) => String(run.id) === String(runId));
      void handleOpenHistoryRun(currentExists ? String(runId) : firstId);
    }
  }, [
    activeTab,
    simulationRuns,
    evolutionRunning,
    steps.simulate.status,
    evolutionGraph,
    evolutionEntries.length,
    runId,
    simulation,
    handleOpenHistoryRun,
  ]);

  const handleReplay = useCallback(async (rid: string) => {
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
      upStep("simulate", { status: "error", message: formatApiError(e, "回放失败") });
    } finally {
      setReplayPlaying(false);
    }
  }, [pid, buildReplayEntries, upStep, scrollReplayToRound]);

  useEffect(() => {
    if (!runId || replayRound == null) return;
    api.getSimulationRoundGraph(pid, runId, replayRound).then(setReplayGraph).catch(() => {});
  }, [pid, runId, replayRound]);

  const handleDeleteRun = useCallback(async (rid: string) => {
    try {
      await api.deleteSimulation(pid, rid);
      const runs = await api.listSimulations(pid);
      queryClient.setQueryData(["simulationRuns", pid], runs);
      if (String(runId) === String(rid)) {
        setRunId(null);
        setSimulation(null);
        setReplayRound(null);
        setReplayGraph(null);
      }
    } catch (e) {
      upStep("simulate", { status: "error", message: formatApiError(e, "删除历史失败") });
    }
  }, [pid, runId, queryClient, upStep]);

  const handleRenameRun = useCallback(async (rid: string) => {
    const name = historyEditingName.trim();
    if (!name) return;
    try {
      await api.updateSimulation(pid, rid, { run_name: name });
      const runs = await api.listSimulations(pid);
      queryClient.setQueryData(["simulationRuns", pid], runs);
      if (String(runId) === String(rid) && simulation) {
        setSimulation({ ...simulation, run: { ...simulation.run, run_name: name } });
      }
      setHistoryEditingId(null);
      setHistoryEditingName("");
    } catch (e) {
      upStep("simulate", { status: "error", message: formatApiError(e, "改名失败") });
    }
  }, [pid, historyEditingName, runId, simulation, queryClient, upStep]);

  const handleReplayPlay = useCallback(async () => {
    if (!simulation) return;
    const sorted = Array.from(new Set(replayEntries.map((entry) => entry.round_no))).sort((a, b) => a - b);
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
  }, [simulation, replayEntries, replayRound, scrollReplayToRound]);

  const handleCreateReport = useCallback(async () => {
    try {
      await api.createReport(pid, {
        run_id: runId ?? undefined,
        title: reportType === "simple" ? "仿真简版报告" : "仿真详细报告",
        mode: reportMode,
        report_type: reportType,
      });
      const reps = await api.listReports(pid);
      const sorted = [...reps].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
      queryClient.setQueryData(["reports", pid], sorted);
      setSelectedReportId(sorted[0]?.id ?? null);
      setActiveTab("reports");
    } catch (e) { toastApiError(e, "创建报告失败"); }
  }, [pid, runId, reportType, reportMode, queryClient]);

  const handleSelectEvolutionRound = useCallback(async (roundNo: number) => {
    setEvolutionCurrentRound(roundNo);
    if (!runId) {
      if (roundNo <= 0 && graph) setEvolutionGraph(graph);
      return;
    }
    try {
      if (roundNo <= 0) {
        const baseGraph = await api.getSimulationRoundGraph(pid, runId, 0);
        setEvolutionGraph(baseGraph);
        return;
      }
      const roundGraph = await api.getSimulationRoundGraph(pid, runId, roundNo);
      setEvolutionGraph(roundGraph);
    } catch (e) {
      toastApiError(e, `加载第 ${roundNo} 轮图谱失败`);
    }
  }, [pid, runId, graph]);

  const handleUpload = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    upStep("import", { status: "loading", message: `上传 ${file.name}...` });
    try {
      await api.uploadDocument(pid, file);
      const d = await api.listDocuments(pid);
      queryClient.setQueryData(["documents", pid], d);
      upStep("import", { status: "done", message: `${d.length} 份材料`, engine: "local" });
    } catch (err) { upStep("import", { status: "error", message: String(err) }); }
  }, [pid, queryClient, upStep]);

  const handleDeleteDocument = useCallback(async (did: string) => {
    const ok = await confirmDialog({
      title: "确认删除这份材料？",
      description: "会同时删除已保存文件。删除后无法恢复。",
      danger: true,
      confirmText: "删除",
    });
    if (!ok) return;
    upStep("import", { status: "loading", message: "正在删除材料..." });
    try {
      await api.deleteDocument(pid, did);
      const d = await api.listDocuments(pid);
      queryClient.setQueryData(["documents", pid], d);
      upStep("import", { status: "done", message: `${d.length} 份材料`, engine: "local" });
    } catch (e) {
      upStep("import", { status: "error", message: formatApiError(e, "删除材料失败") });
    }
  }, [pid, queryClient, upStep]);

  return {
    /* Data */
    project, documents, entities, agents, graph, timeline, simulationRuns, reports,
    /* Computed */
    entityNameById, graphNodeLabelById, selectedReport, selectedAgent, roundNos,
    /* UI state */
    simulation, runId, activeTab, selectedRound, simRoundsInput, simNarrative,
    extractMaxEntities, extractMaxRelationships, agentInitCountInput, selectedAgentId,
    agentForm, agentSaving, historyEditingId, historyEditingName,
    replayRound, replayGraph, replayPlaying, simView, replayEntries, replayLoading, replayCurrentRound,
    steps, promoteOpen, promoteNode, promoteRoleType, promoting,
    selectedReportId, chatMessage, simMode, reportMode, reportType, chatMode,
    chatCitations, chatLoading, chatHistory, chatMsgSeqRef,
    evolutionGraph, evolutionEntries, evolutionRunning, evolutionCurrentRound,
    aliveRef, lastEvoHydrateKeyRef, tabBodyScrollRef, evoGraphRepaintKey,
    /* Setters */
    setActiveTab, setSelectedRound, setSimRoundsInput, setSimNarrative,
    setExtractMaxEntities, setExtractMaxRelationships, setAgentInitCountInput,
    setSelectedAgentId, setAgentForm, setHistoryEditingId, setHistoryEditingName,
    setReplayRound, setReplayGraph, setReplayPlaying, setSimView,
    setReplayEntries, setReplayLoading, setReplayCurrentRound,
    setPromoteOpen, setPromoteNode, setPromoteRoleType,
    setSelectedReportId, setChatMessage, setSimMode, setReportMode, setReportType,
    setChatMode, setChatCitations, setChatLoading, setChatHistory, setChatAnswer,
    setEvolutionGraph, setEvolutionEntries, setEvolutionRunning, setEvolutionCurrentRound,
    setSimulation, setRunId,
    /* Handlers */
    handleImportDemo, handleExtract, handleInitAgents, handleSaveAgentConfig,
    handleSimulate, handleOpenHistoryRun, handleReplay, handleDeleteRun,
    handleRenameRun, handleReplayPlay, handleCreateReport, handleUpload,
    handleDeleteDocument, handleDownloadReport, handleSendReportChat,
    handleGraphTapNode, handleConfirmPromote, handleSelectEvolutionRound, upStep, refreshAgentsAndGraph,
  };
}
