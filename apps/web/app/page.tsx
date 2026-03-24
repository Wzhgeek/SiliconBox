"use client";

import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
import { motion } from "framer-motion";
import { useEffect, useMemo, useRef, useState } from "react";

type ApiResponse<T> = {
  code: number;
  message: string;
  data: T;
};

type Project = {
  id: string;
  code: string;
  name: string;
  scenario_type: string;
  status: string;
  description?: string | null;
};

type ProjectDetail = Project & {
  document_count: number;
  job_count: number;
};

type DocumentItem = {
  id: string;
  project_id: string;
  name: string;
  source_type: string;
  file_type: string;
  storage_path: string;
  content_text?: string | null;
  parse_status: string;
  parse_error?: string | null;
  meta_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

type JobItem = {
  id: string;
  project_id: string;
  job_type: string;
  status: string;
  progress: number;
  request_json: Record<string, unknown>;
  result_json: Record<string, unknown>;
  error_message?: string | null;
  created_at: string;
  started_at?: string | null;
  finished_at?: string | null;
};

type ExtractResponse = {
  job_id: string;
  status: string;
  provider: string;
  entity_count: number;
  relationship_count: number;
  timeline_event_count: number;
};

type Entity = {
  id: string;
  entity_type: string;
  name: string;
  summary?: string | null;
};

type TimelineEvent = {
  id: string;
  event_code: string;
  title: string;
  description?: string | null;
  happened_at_label?: string | null;
  round_no?: number | null;
  event_type: string;
  payload_json: Record<string, unknown>;
  related_entity_ids?: string[];
  run_id?: string | null;
  branch_id?: string | null;
};

type Agent = {
  id: string;
  role_type: string;
  status: string;
  goals_json: string[];
  beliefs_json: string[];
  action_space_json: string[];
  persona_json: Record<string, unknown>;
};

type GraphNode = {
  id: string;
  label: string;
  type: string;
  attrs: Record<string, unknown>;
};

type GraphEdge = {
  id: string;
  source: string;
  target: string;
  type: string;
  weight?: number | null;
};

type Graph = {
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: { node_count: number; edge_count: number };
};

type WorldState = {
  id: string;
  round_no: number;
  snapshot_json: Record<string, unknown>;
};

type SimulationDetail = {
  run: {
    id: string;
    run_name: string;
    current_round: number;
    max_rounds: number;
    summary_json: Record<string, number>;
    based_on_branch_id?: string | null;
    parent_run_id?: string | null;
    status: string;
  };
  states: WorldState[];
  events: TimelineEvent[];
};

type SimulationCreateResponse = {
  run_id: string;
  status: string;
  current_round: number;
  total_events: number;
};

type Branch = {
  id: string;
  branch_name: string;
  trigger_round_no: number;
  trigger_reason?: string | null;
  probability_score?: number | null;
  risk_score?: number | null;
  branch_status: string;
  run_id: string;
};

type Intervention = {
  id: string;
  title: string;
  intervention_type: string;
  target_round_no?: number | null;
  status: string;
  raw_input: string;
  branch_id?: string | null;
  run_id?: string | null;
};

type TabKey = "control" | "agents" | "branches" | "inspector";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";

const NODE_COLORS: Record<string, string> = {
  person: "#6bf3c8",
  org: "#6ea9ff",
  organization: "#6ea9ff",
  place: "#e9b468",
  event: "#ff8f63",
  evidence: "#c58dff",
  resource: "#8ea4ff",
};

const EDGE_COLORS: Record<string, string> = {
  knows: "#5f9fff",
  supports: "#6bf3c8",
  opposes: "#ff697a",
  caused_by: "#ff8f63",
  suggests: "#e9b468",
  conflicts_with: "#ff697a",
  participates_in: "#c58dff",
};

const TAB_LABELS: Array<{ key: TabKey; label: string }> = [
  { key: "control", label: "Control" },
  { key: "agents", label: "Agents" },
  { key: "branches", label: "Branches" },
  { key: "inspector", label: "Inspector" },
];

async function fetcher<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }

  const data = (await response.json()) as ApiResponse<T>;
  return data.data;
}

function asStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is string => typeof item === "string");
}

function getEventEntityIds(event: TimelineEvent): string[] {
  return event.related_entity_ids ?? asStringArray(event.payload_json.related_entity_ids);
}

function buildGraphElements(graph: Graph | null, hiddenTypes: string[]): ElementDefinition[] {
  if (!graph) return [];

  const hidden = new Set(hiddenTypes);
  const visibleNodes = graph.nodes.filter((node) => !hidden.has(node.type));
  const visibleNodeIds = new Set(visibleNodes.map((node) => node.id));
  const visibleEdges = graph.edges.filter(
    (edge) => visibleNodeIds.has(edge.source) && visibleNodeIds.has(edge.target),
  );

  return [
    ...visibleNodes.map((node) => ({
      data: {
        id: node.id,
        label: node.label,
        type: node.type,
        color: NODE_COLORS[node.type] ?? "#91a6c4",
      },
    })),
    ...visibleEdges.map((edge) => ({
      data: {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        type: edge.type,
        color: EDGE_COLORS[edge.type] ?? "#91a6c4",
      },
    })),
  ];
}

export default function HomePage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectDetail, setProjectDetail] = useState<ProjectDetail | null>(null);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [entities, setEntities] = useState<Entity[]>([]);
  const [graph, setGraph] = useState<Graph | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [interventions, setInterventions] = useState<Intervention[]>([]);
  const [simulation, setSimulation] = useState<SimulationDetail | null>(null);
  const [latestJob, setLatestJob] = useState<JobItem | null>(null);
  const [status, setStatus] = useState("加载项目中");
  const [error, setError] = useState("");
  const [interventionText, setInterventionText] = useState("在第2轮前让监控录像公开");
  const [interventionTitle, setInterventionTitle] = useState("关键监控录像提前曝光");
  const [simulationRounds, setSimulationRounds] = useState(3);
  const [selectedNodeId, setSelectedNodeId] = useState("");
  const [activeEventId, setActiveEventId] = useState("");
  const [searchValue, setSearchValue] = useState("");
  const [hiddenTypes, setHiddenTypes] = useState<string[]>([]);
  const [activeTab, setActiveTab] = useState<TabKey>("control");

  const graphContainerRef = useRef<HTMLDivElement | null>(null);
  const cytoscapeRef = useRef<Core | null>(null);

  const selectedEntity = useMemo(
    () => entities.find((entity) => entity.id === selectedNodeId) ?? null,
    [entities, selectedNodeId],
  );

  const activeEvent = useMemo(
    () => timeline.find((event) => event.id === activeEventId) ?? null,
    [timeline, activeEventId],
  );

  const entityTypes = useMemo(
    () => Array.from(new Set(graph?.nodes.map((node) => node.type) ?? [])),
    [graph],
  );

  const filteredTimeline = useMemo(() => {
    if (activeEvent) return timeline;
    if (!selectedEntity) return timeline;
    return timeline.filter((event) => {
      const ids = getEventEntityIds(event);
      if (ids.includes(selectedEntity.id)) return true;
      const haystack = `${event.title} ${event.description ?? ""}`.toLowerCase();
      return haystack.includes(selectedEntity.name.toLowerCase());
    });
  }, [activeEvent, selectedEntity, timeline]);

  const selectedEntityAgents = useMemo(() => {
    if (!selectedEntity) return [];
    return agents.filter(
      (agent) => String(agent.persona_json.entity_name ?? "") === selectedEntity.name,
    );
  }, [agents, selectedEntity]);

  const selectedEventEntityNames = useMemo(() => {
    if (!activeEvent) return [];
    return getEventEntityIds(activeEvent)
      .map((id) => entities.find((entity) => entity.id === id)?.name)
      .filter((item): item is string => Boolean(item));
  }, [activeEvent, entities]);

  useEffect(() => {
    void loadProjects();
  }, []);

  useEffect(() => {
    if (!selectedProjectId) return;
    void loadProjectWorkspace(selectedProjectId);
  }, [selectedProjectId]);

  useEffect(() => {
    const container = graphContainerRef.current;
    const elements = buildGraphElements(graph, hiddenTypes);
    if (!container) return;

    cytoscapeRef.current?.destroy();

    if (elements.length === 0) {
      cytoscapeRef.current = null;
      return;
    }

    const cy = cytoscape({
      container,
      elements,
      layout: {
        name: "cose",
        animate: false,
        padding: 28,
        nodeRepulsion: 18000,
        edgeElasticity: 160,
      },
      style: [
        {
          selector: "node",
          style: {
            "background-color": "data(color)",
            label: "data(label)",
            color: "#eef5ff",
            "font-size": 11,
            "font-family": "IBM Plex Sans",
            "text-wrap": "wrap",
            "text-max-width": 90,
            "text-valign": "bottom",
            "text-margin-y": 8,
            width: 18,
            height: 18,
            "border-width": 2,
            "border-color": "#08111d",
          },
        },
        {
          selector: "edge",
          style: {
            width: 1.5,
            "line-color": "data(color)",
            "target-arrow-color": "data(color)",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            opacity: 0.55,
          },
        },
        { selector: ".dimmed", style: { opacity: 0.08 } },
        {
          selector: ".selected",
          style: {
            opacity: 1,
            "border-color": "#ffffff",
            "border-width": 3,
            width: 24,
            height: 24,
            "z-index": 999,
          },
        },
        {
          selector: ".event-focus",
          style: {
            opacity: 1,
            "line-color": "#ff8f63",
            "target-arrow-color": "#ff8f63",
            width: 3,
          },
        },
        {
          selector: ".search-focus",
          style: {
            opacity: 1,
            "border-color": "#6ea9ff",
            "border-width": 4,
            width: 26,
            height: 26,
          },
        },
      ] as any,
    });

    cy.on("tap", "node", (event) => {
      setSelectedNodeId(String(event.target.id()));
      setActiveEventId("");
      setActiveTab("inspector");
    });

    cy.on("tap", (event) => {
      if (event.target === cy) {
        setSelectedNodeId("");
        setActiveEventId("");
      }
    });

    cy.fit(undefined, 36);
    cytoscapeRef.current = cy;

    return () => {
      cy.destroy();
      cytoscapeRef.current = null;
    };
  }, [graph, hiddenTypes]);

  useEffect(() => {
    const cy = cytoscapeRef.current;
    if (!cy) return;

    cy.elements().removeClass("dimmed selected event-focus search-focus");

    if (activeEvent) {
      const relatedIds = getEventEntityIds(activeEvent);
      if (relatedIds.length > 0) {
        cy.elements().addClass("dimmed");
        relatedIds.forEach((id) => {
          const node = cy.getElementById(id);
          node.removeClass("dimmed").addClass("selected");
          node.connectedEdges().removeClass("dimmed").addClass("event-focus");
          node.connectedEdges().connectedNodes().removeClass("dimmed");
        });
      }
      return;
    }

    if (selectedNodeId) {
      cy.elements().addClass("dimmed");
      const node = cy.getElementById(selectedNodeId);
      node.removeClass("dimmed").addClass("selected");
      node.connectedEdges().removeClass("dimmed");
      node.connectedEdges().connectedNodes().removeClass("dimmed");
    }
  }, [activeEvent, selectedNodeId]);

  useEffect(() => {
    const cy = cytoscapeRef.current;
    if (!cy) return;

    cy.elements().removeClass("search-focus");
    const query = searchValue.trim().toLowerCase();
    if (!query) return;

    const matched = cy.nodes().filter((node) => {
      const label = String(node.data("label") ?? "").toLowerCase();
      return label.includes(query);
    });

    if (matched.length > 0) {
      matched.addClass("search-focus");
      cy.animate({ fit: { eles: matched, padding: 100 }, duration: 250 });
    }
  }, [searchValue, graph, hiddenTypes]);

  async function loadProjects() {
    try {
      const projectList = await fetcher<Project[]>("/projects");
      setProjects(projectList);
      if (projectList.length > 0) {
        setSelectedProjectId(projectList[0].id);
      }
      setStatus("项目已加载");
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载项目失败");
    }
  }

  async function loadProjectWorkspace(projectId: string) {
    try {
      setStatus("同步项目工作台");
      const [
        detail,
        documentData,
        entityData,
        graphData,
        timelineData,
        agentData,
        branchData,
        interventionData,
      ] = await Promise.all([
        fetcher<ProjectDetail>(`/projects/${projectId}`),
        fetcher<DocumentItem[]>(`/projects/${projectId}/documents`).catch(() => []),
        fetcher<Entity[]>(`/projects/${projectId}/entities`),
        fetcher<Graph>(`/projects/${projectId}/graph`),
        fetcher<TimelineEvent[]>(`/projects/${projectId}/timeline`),
        fetcher<Agent[]>(`/projects/${projectId}/agents`).catch(() => []),
        fetcher<Branch[]>(`/projects/${projectId}/branches`).catch(() => []),
        fetcher<Intervention[]>(`/projects/${projectId}/interventions`).catch(() => []),
      ]);

      setProjectDetail(detail);
      setDocuments(documentData);
      setEntities(entityData);
      setGraph(graphData);
      setTimeline(timelineData);
      setAgents(agentData);
      setBranches(branchData);
      setInterventions(interventionData);
      setSimulation(null);
      setLatestJob(null);
      setSelectedNodeId(entityData[0]?.id ?? "");
      setActiveEventId("");
      setSearchValue("");
      setHiddenTypes([]);
      setStatus("工作台已同步");
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "同步项目失败");
    }
  }

  async function postJson<T>(path: string, body: Record<string, unknown>) {
    return fetcher<T>(path, {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  async function handleImportDemo() {
    if (!selectedProjectId) return;
    setStatus("导入 demo 文档");
    await postJson<{ document_id: string; parse_status: string }>(
      `/projects/${selectedProjectId}/documents/import-demo`,
      { demo_dataset_code: "case_demo_001" },
    );
    const [detail, docs] = await Promise.all([
      fetcher<ProjectDetail>(`/projects/${selectedProjectId}`),
      fetcher<DocumentItem[]>(`/projects/${selectedProjectId}/documents`),
    ]);
    setProjectDetail(detail);
    setDocuments(docs);
    setStatus("demo 文档已导入");
  }

  async function handleExtract() {
    if (!selectedProjectId) return;
    setStatus("执行抽取");
    const result = await postJson<ExtractResponse>(`/projects/${selectedProjectId}/extract`, {});
    const job = await fetcher<JobItem>(`/jobs/${result.job_id}`);
    setLatestJob(job);
    await loadProjectWorkspace(selectedProjectId);
    setLatestJob(job);
    setStatus("抽取完成");
  }

  async function handleInitAgents() {
    if (!selectedProjectId) return;
    setStatus("初始化 Agent");
    await postJson<{ agent_count: number; provider: string; roles: string[] }>(
      `/projects/${selectedProjectId}/agents/init`,
      {},
    );
    const agentData = await fetcher<Agent[]>(`/projects/${selectedProjectId}/agents`);
    setAgents(agentData);
    setActiveTab("agents");
    setStatus("Agent 已初始化");
  }

  async function handleSimulation() {
    if (!selectedProjectId) return;
    setStatus("运行模拟");
    const run = await postJson<SimulationCreateResponse>(
      `/projects/${selectedProjectId}/simulations`,
      { max_rounds: simulationRounds },
    );
    const detail = await fetcher<SimulationDetail>(
      `/projects/${selectedProjectId}/simulations/${run.run_id}`,
    );
    setSimulation(detail);
    setActiveTab("control");
    setStatus("模拟完成");
  }

  async function handleIntervention() {
    if (!selectedProjectId || !simulation?.run.id) return;
    setStatus("创建干预并重新推演");
    const intervention = await postJson<{ intervention_id: string; status: string }>(
      `/projects/${selectedProjectId}/interventions`,
      {
        run_id: simulation.run.id,
        target_round_no: 2,
        intervention_type: "evidence_revealed",
        title: interventionTitle,
        raw_input: interventionText,
      },
    );
    const applyResult = await postJson<{ branch_id: string; run_id: string; status: string }>(
      `/projects/${selectedProjectId}/interventions/${intervention.intervention_id}/apply`,
      {
        new_run_name: `${interventionTitle}_branch`,
        max_rounds: simulationRounds,
      },
    );
    const [detail, branchData, interventionData] = await Promise.all([
      fetcher<SimulationDetail>(
        `/projects/${selectedProjectId}/simulations/${applyResult.run_id}`,
      ),
      fetcher<Branch[]>(`/projects/${selectedProjectId}/branches`),
      fetcher<Intervention[]>(`/projects/${selectedProjectId}/interventions`),
    ]);
    setSimulation(detail);
    setBranches(branchData);
    setInterventions(interventionData);
    setActiveTab("branches");
    setStatus("分支推演完成");
  }

  function toggleType(type: string) {
    setHiddenTypes((current) =>
      current.includes(type) ? current.filter((item) => item !== type) : [...current, type],
    );
  }

  function handleFit() {
    cytoscapeRef.current?.fit(undefined, 36);
  }

  function handleReset() {
    setSearchValue("");
    setHiddenTypes([]);
    setSelectedNodeId("");
    setActiveEventId("");
    window.requestAnimationFrame(() => {
      cytoscapeRef.current?.fit(undefined, 36);
    });
  }

  return (
    <div className="browser-shell">
      <motion.header
        className="topbar"
        initial={{ opacity: 0, y: -12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
      >
        <div className="topbar-brand">
          <span className="brand-kicker">Simulation Cockpit</span>
          <div className="topbar-title">Silicon Sandbox</div>
        </div>

        <div className="topbar-project">
          <select value={selectedProjectId} onChange={(event) => setSelectedProjectId(event.target.value)}>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
          <div className="topbar-meta">
            <span className="pill">{projectDetail?.scenario_type ?? "-"}</span>
            <span className="pill">{status}</span>
            {error ? <span className="pill danger">{error}</span> : null}
          </div>
        </div>

        <div className="topbar-actions">
          <button className="ghost-btn" onClick={() => void handleImportDemo()} type="button">
            导入 Demo
          </button>
          <button className="ghost-btn" onClick={() => void handleExtract()} type="button">
            抽取
          </button>
          <button className="ghost-btn" onClick={() => void handleInitAgents()} type="button">
            Agents
          </button>
          <button className="ghost-btn" onClick={() => void handleSimulation()} type="button">
            模拟
          </button>
        </div>
      </motion.header>

      <main className="workspace-shell">
        <section className="graph-pane">
          <div className="graph-toolbar">
            <div className="graph-toolbar-main">
              <input
                className="search-input"
                value={searchValue}
                onChange={(event) => setSearchValue(event.target.value)}
                placeholder="搜索节点名称"
              />
              <div className="toolbar-actions">
                <button className="ghost-btn" onClick={handleFit} type="button">
                  Fit
                </button>
                <button className="ghost-btn" onClick={handleReset} type="button">
                  Reset
                </button>
              </div>
            </div>
            <div className="filter-row">
              {entityTypes.map((type) => {
                const hidden = hiddenTypes.includes(type);
                return (
                  <button
                    key={type}
                    className={`filter-chip ${hidden ? "is-muted" : "is-active"}`}
                    onClick={() => toggleType(type)}
                    type="button"
                  >
                    <span
                      className="legend-dot"
                      style={{ backgroundColor: NODE_COLORS[type] ?? "#91a6c4" }}
                    />
                    {type}
                  </button>
                );
              })}
            </div>
          </div>
          <div className="graph-stage-browser">
            <div className="graph-canvas browser-canvas" ref={graphContainerRef} />
          </div>
          <div className="graph-footer">
            <span>{graph?.stats.node_count ?? 0} nodes</span>
            <span>{graph?.stats.edge_count ?? 0} edges</span>
            <span>{projectDetail?.document_count ?? 0} documents</span>
          </div>
        </section>

        <section className="timeline-pane">
          <div className="pane-header">
            <div>
              <div className="pane-title">Timeline</div>
              <div className="pane-copy">抽取事件与模拟事件放在同一条演化轴里。</div>
            </div>
            <span className="pill">{filteredTimeline.length} events</span>
          </div>

          <div className="timeline-stream">
            {filteredTimeline.length ? (
              filteredTimeline.map((event) => {
                const isActive = event.id === activeEventId;
                const relatedIds = getEventEntityIds(event);
                return (
                  <button
                    className={`timeline-item ${isActive ? "is-active" : ""}`}
                    key={event.id}
                    onClick={() => setActiveEventId(isActive ? "" : event.id)}
                    type="button"
                  >
                    <div className="timeline-badge">
                      {event.happened_at_label ?? `round ${event.round_no ?? "-"}`}
                    </div>
                    <div className="timeline-content">
                      <div className="timeline-topline">
                        <strong>{event.title}</strong>
                        <span>{event.event_type}</span>
                      </div>
                      <div className="muted">{event.description ?? "没有事件描述。"}</div>
                      <small className="muted">
                        {relatedIds.length ? `${relatedIds.length} related nodes` : event.event_code}
                      </small>
                    </div>
                  </button>
                );
              })
            ) : (
              <div className="empty-state">当前没有时间线事件。</div>
            )}
          </div>

          <div className="documents-pane">
            <div className="pane-header tight">
              <div>
                <div className="pane-title">Documents</div>
                <div className="pane-copy">当前项目材料与解析状态。</div>
              </div>
              <span className="pill">{documents.length} docs</span>
            </div>

            <div className="documents-list">
              {documents.length ? (
                documents.map((document) => (
                  <div className="list-row" key={document.id}>
                    <strong>{document.name}</strong>
                    <small>
                      {document.file_type} / {document.source_type}
                    </small>
                    <span className="muted">{document.parse_status}</span>
                  </div>
                ))
              ) : (
                <div className="empty-state">当前还没有文档，先导入 demo。</div>
              )}
            </div>
          </div>
        </section>

        <aside className="control-pane">
          <div className="tabbar">
            {TAB_LABELS.map((tab) => (
              <button
                key={tab.key}
                className={`tab-btn ${activeTab === tab.key ? "is-active" : ""}`}
                onClick={() => setActiveTab(tab.key)}
                type="button"
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="control-body">
            {activeTab === "control" ? (
              <div className="panel-scroll panel-stack">
                <div className="mini-stats">
                  <div className="metric-card">
                    <span className="metric-label">Entities</span>
                    <strong>{entities.length}</strong>
                  </div>
                  <div className="metric-card">
                    <span className="metric-label">Agents</span>
                    <strong>{agents.length}</strong>
                  </div>
                  <div className="metric-card">
                    <span className="metric-label">Branches</span>
                    <strong>{branches.length}</strong>
                  </div>
                  <div className="metric-card">
                    <span className="metric-label">Jobs</span>
                    <strong>{projectDetail?.job_count ?? 0}</strong>
                  </div>
                </div>

                <div className="list-row">
                  <strong>Current run</strong>
                  <small>{simulation?.run.run_name ?? "尚未运行模拟"}</small>
                  <span className="muted">
                    {simulation
                      ? `${simulation.run.current_round}/${simulation.run.max_rounds} rounds`
                      : "点击顶部“模拟”开始"}
                  </span>
                </div>

                <div className="control-grid">
                  <label className="field-label">
                    <span>Simulation rounds</span>
                    <input
                      type="number"
                      min={1}
                      max={10}
                      value={simulationRounds}
                      onChange={(event) => setSimulationRounds(Number(event.target.value) || 3)}
                    />
                  </label>
                  <button className="primary-btn" onClick={() => void handleSimulation()} type="button">
                    运行模拟
                  </button>
                </div>

                <div className="control-grid">
                  <label className="field-label">
                    <span>Intervention title</span>
                    <input
                      value={interventionTitle}
                      onChange={(event) => setInterventionTitle(event.target.value)}
                      placeholder="干预标题"
                    />
                  </label>
                  <label className="field-label">
                    <span>Intervention prompt</span>
                    <textarea
                      value={interventionText}
                      onChange={(event) => setInterventionText(event.target.value)}
                      placeholder="输入干预说明"
                    />
                  </label>
                  <button
                    className="primary-btn"
                    onClick={() => void handleIntervention()}
                    type="button"
                    disabled={!simulation}
                  >
                    创建干预并重推演
                  </button>
                </div>

                <div className="pane-header tight">
                  <div>
                    <div className="pane-title">Latest job</div>
                    <div className="pane-copy">抽取任务执行结果。</div>
                  </div>
                </div>

                {latestJob ? (
                  <div className="list-row">
                    <strong>{latestJob.job_type}</strong>
                    <small>{latestJob.status}</small>
                    <span className="muted">
                      progress {latestJob.progress} / entities{" "}
                      {String(latestJob.result_json.entity_count ?? "-")}
                    </span>
                  </div>
                ) : (
                  <div className="empty-state">还没有 job 结果，先执行抽取。</div>
                )}

                {simulation ? (
                  <div className="list">
                    {simulation.states.map((state) => (
                      <div className="list-row" key={state.id}>
                        <strong>Round {state.round_no}</strong>
                        <small>checkpoint</small>
                        <span className="muted">
                          {String(state.snapshot_json.metrics ?? "snapshot ready")}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}

            {activeTab === "agents" ? (
              <div className="panel-scroll panel-stack">
                <button className="primary-btn" onClick={() => void handleInitAgents()} type="button">
                  初始化 Agent
                </button>
                <div className="list">
                  {agents.length ? (
                    agents.map((agent) => (
                      <div className="list-row" key={agent.id}>
                        <strong>
                          {String(agent.persona_json.entity_name ?? "unknown")} / {agent.role_type}
                        </strong>
                        <small>{agent.goals_json.join(" · ")}</small>
                        <span className="muted">{agent.action_space_json.join(", ")}</span>
                      </div>
                    ))
                  ) : (
                    <div className="empty-state">还没有 Agent。</div>
                  )}
                </div>
              </div>
            ) : null}

            {activeTab === "branches" ? (
              <div className="panel-scroll panel-stack">
                <div className="list">
                  {branches.length ? (
                    branches.map((branch) => (
                      <div className="list-row" key={branch.id}>
                        <strong>{branch.branch_name}</strong>
                        <small>
                          round {branch.trigger_round_no} / probability {branch.probability_score ?? "-"}
                        </small>
                        <span className="muted">{branch.trigger_reason ?? branch.branch_status}</span>
                      </div>
                    ))
                  ) : (
                    <div className="empty-state">还没有分支。</div>
                  )}
                </div>
                <div className="list">
                  {interventions.length ? (
                    interventions.map((intervention) => (
                      <div className="list-row" key={intervention.id}>
                        <strong>{intervention.title}</strong>
                        <small>
                          {intervention.intervention_type} / round {intervention.target_round_no ?? "-"}
                        </small>
                        <span className="muted">{intervention.status}</span>
                      </div>
                    ))
                  ) : (
                    <div className="empty-state">当前没有 intervention。</div>
                  )}
                </div>
              </div>
            ) : null}

            {activeTab === "inspector" ? (
              <div className="panel-scroll panel-stack">
                {selectedEntity ? (
                  <>
                    <div className="inspector-hero">
                      <span
                        className="entity-chip"
                        style={{
                          color: NODE_COLORS[selectedEntity.entity_type] ?? "#91a6c4",
                          borderColor: NODE_COLORS[selectedEntity.entity_type] ?? "#91a6c4",
                        }}
                      >
                        {selectedEntity.entity_type}
                      </span>
                      <div className="inspector-title">{selectedEntity.name}</div>
                      <div className="muted">{selectedEntity.summary ?? "没有摘要。"}</div>
                    </div>
                    <div className="mini-stats">
                      <div className="metric-card">
                        <span className="metric-label">Agents</span>
                        <strong>{selectedEntityAgents.length}</strong>
                      </div>
                      <div className="metric-card">
                        <span className="metric-label">Related events</span>
                        <strong>{filteredTimeline.length}</strong>
                      </div>
                    </div>
                    <div className="list">
                      {selectedEntityAgents.length ? (
                        selectedEntityAgents.map((agent) => (
                          <div className="list-row" key={agent.id}>
                            <strong>{agent.role_type}</strong>
                            <small>{agent.goals_json.join(" · ")}</small>
                            <span className="muted">{agent.action_space_json.join(", ")}</span>
                          </div>
                        ))
                      ) : (
                        <div className="empty-state">当前实体还没有对应 Agent。</div>
                      )}
                    </div>
                  </>
                ) : activeEvent ? (
                  <>
                    <div className="inspector-hero">
                      <span className="entity-chip warm">event</span>
                      <div className="inspector-title">{activeEvent.title}</div>
                      <div className="muted">{activeEvent.description ?? "没有事件描述。"}</div>
                    </div>
                    <div className="list-row">
                      <strong>关联实体</strong>
                      <small>
                        {selectedEventEntityNames.length
                          ? selectedEventEntityNames.join(" · ")
                          : "当前事件没有结构化关联实体"}
                      </small>
                    </div>
                  </>
                ) : (
                  <div className="empty-state">先从图谱或时间线选中一个对象。</div>
                )}
              </div>
            ) : null}
          </div>
        </aside>
      </main>
    </div>
  );
}
