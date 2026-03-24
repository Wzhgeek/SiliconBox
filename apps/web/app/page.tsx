"use client";

import { motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";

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
  payload_json: Record<string, unknown>;
};

type Agent = {
  id: string;
  role_type: string;
  goals_json: string[];
  beliefs_json: string[];
  action_space_json: string[];
  persona_json: Record<string, unknown>;
};

type Graph = {
  nodes: Array<{ id: string; label: string; type: string; attrs: Record<string, unknown> }>;
  edges: Array<{ id: string; source: string; target: string; type: string; weight?: number | null }>;
  stats: { node_count: number; edge_count: number };
};

type SimulationDetail = {
  run: {
    id: string;
    run_name: string;
    current_round: number;
    max_rounds: number;
    summary_json: Record<string, number>;
  };
  states: Array<{ id: string; round_no: number; snapshot_json: Record<string, unknown> }>;
  events: TimelineEvent[];
};

type Branch = {
  id: string;
  branch_name: string;
  trigger_round_no: number;
  trigger_reason?: string | null;
  probability_score?: number | null;
  risk_score?: number | null;
  run_id: string;
};

type Intervention = {
  id: string;
  title: string;
  intervention_type: string;
  target_round_no?: number | null;
  status: string;
};

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";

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

export default function HomePage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [entities, setEntities] = useState<Entity[]>([]);
  const [graph, setGraph] = useState<Graph | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [interventions, setInterventions] = useState<Intervention[]>([]);
  const [simulation, setSimulation] = useState<SimulationDetail | null>(null);
  const [status, setStatus] = useState<string>("加载项目中");
  const [error, setError] = useState<string>("");
  const [interventionText, setInterventionText] = useState("在第2轮前让监控录像公开");
  const [interventionTitle, setInterventionTitle] = useState("关键监控录像提前曝光");

  const selectedProject = useMemo(
    () => projects.find((item) => item.id === selectedProjectId) ?? null,
    [projects, selectedProjectId],
  );

  useEffect(() => {
    void loadProjects();
  }, []);

  useEffect(() => {
    if (!selectedProjectId) return;
    void loadProjectWorkspace(selectedProjectId);
  }, [selectedProjectId]);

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
      const [entityData, graphData, timelineData, agentData, branchData, interventionData] =
        await Promise.all([
          fetcher<Entity[]>(`/projects/${projectId}/entities`),
          fetcher<Graph>(`/projects/${projectId}/graph`),
          fetcher<TimelineEvent[]>(`/projects/${projectId}/timeline`),
          fetcher<Agent[]>(`/projects/${projectId}/agents`).catch(() => []),
          fetcher<Branch[]>(`/projects/${projectId}/branches`).catch(() => []),
          fetcher<Intervention[]>(`/projects/${projectId}/interventions`).catch(() => []),
        ]);

      setEntities(entityData);
      setGraph(graphData);
      setTimeline(timelineData);
      setAgents(agentData);
      setBranches(branchData);
      setInterventions(interventionData);
      setSimulation(null);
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

  async function handleExtract() {
    if (!selectedProjectId) return;
    setStatus("执行抽取");
    await postJson(`/projects/${selectedProjectId}/extract`, {});
    await loadProjectWorkspace(selectedProjectId);
  }

  async function handleInitAgents() {
    if (!selectedProjectId) return;
    setStatus("初始化 Agent");
    await postJson(`/projects/${selectedProjectId}/agents/init`, {});
    const agentData = await fetcher<Agent[]>(`/projects/${selectedProjectId}/agents`);
    setAgents(agentData);
    setStatus("Agent 已初始化");
  }

  async function handleSimulation() {
    if (!selectedProjectId) return;
    setStatus("运行模拟");
    const run = await postJson<{ run_id: string }>(`/projects/${selectedProjectId}/simulations`, {
      max_rounds: 3,
    });
    const detail = await fetcher<SimulationDetail>(
      `/projects/${selectedProjectId}/simulations/${run.run_id}`,
    );
    setSimulation(detail);
    setStatus("模拟完成");
  }

  async function handleIntervention() {
    if (!selectedProjectId || !simulation?.run.id) return;
    setStatus("创建干预并重新推演");
    const intervention = await postJson<{ intervention_id: string }>(
      `/projects/${selectedProjectId}/interventions`,
      {
        run_id: simulation.run.id,
        target_round_no: 2,
        intervention_type: "evidence_revealed",
        title: interventionTitle,
        raw_input: interventionText,
      },
    );
    const applyResult = await postJson<{ run_id: string }>(
      `/projects/${selectedProjectId}/interventions/${intervention.intervention_id}/apply`,
      {
        new_run_name: `${interventionTitle}_branch`,
        max_rounds: 3,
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
    setStatus("分支推演完成");
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-kicker">Simulation Console</span>
          <div className="brand-title">Silicon Sandbox</div>
          <div className="brand-copy">
            以世界状态为中心的推演工作台。先看结构，再看角色，再看分支。
          </div>
        </div>

        <div className="project-list">
          {projects.map((project) => (
            <button
              key={project.id}
              className={`project-button ${selectedProjectId === project.id ? "is-active" : ""}`}
              onClick={() => setSelectedProjectId(project.id)}
              type="button"
            >
              <span className="project-name">{project.name}</span>
              <span className="project-meta">
                {project.scenario_type} / {project.status}
              </span>
            </button>
          ))}
        </div>
      </aside>

      <main className="main">
        <motion.section
          className="hero"
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <div className="hero-copy">
            <div>
              <div className="brand-kicker">World State First</div>
              <div className="hero-title">{selectedProject?.name ?? "选择一个项目"}</div>
              <p className="hero-subtitle">
                当前前端直接对接现有后端接口，覆盖抽取、时间线、Agent、模拟和分支重推演。
              </p>
            </div>
            <div className="hero-actions">
              <button className="primary-btn" onClick={() => void handleExtract()} type="button">
                重新抽取
              </button>
              <button className="secondary-btn" onClick={() => void handleInitAgents()} type="button">
                初始化 Agent
              </button>
              <button className="secondary-btn" onClick={() => void handleSimulation()} type="button">
                运行模拟
              </button>
            </div>
          </div>

          <div className="hero-aside">
            <div className="status-line">
              <span className="pill">{status}</span>
              {error ? <span className="pill danger">{error}</span> : null}
            </div>
            <div className="metric-grid">
              <div className="metric">
                <div className="metric-label">Entities</div>
                <div className="metric-value">{entities.length}</div>
              </div>
              <div className="metric">
                <div className="metric-label">Agents</div>
                <div className="metric-value">{agents.length}</div>
              </div>
              <div className="metric">
                <div className="metric-label">Branches</div>
                <div className="metric-value">{branches.length}</div>
              </div>
            </div>
          </div>
        </motion.section>

        <div className="workspace">
          <div className="stack">
            <motion.section
              className="section"
              initial={{ opacity: 0, y: 28 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.08, duration: 0.45 }}
            >
              <div className="section-head">
                <div>
                  <div className="section-title">世界图谱</div>
                  <div className="section-copy">先看节点与关系，不做卡片墙。</div>
                </div>
                <span className="pill">
                  {graph?.stats.node_count ?? 0} nodes / {graph?.stats.edge_count ?? 0} edges
                </span>
              </div>
              <div className="section-body graph-board">
                {graph?.nodes.length ? (
                  graph.nodes.slice(0, 8).map((node) => (
                    <div className="graph-node" key={node.id}>
                      <div className="graph-node-type">{node.type}</div>
                      <div>
                        <strong>{node.label}</strong>
                        <div className="muted">{String(node.attrs?.source_method ?? "unknown")}</div>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="empty-state">没有图谱数据。</div>
                )}
              </div>
            </motion.section>

            <motion.section
              className="section"
              initial={{ opacity: 0, y: 28 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.14, duration: 0.45 }}
            >
              <div className="section-head">
                <div>
                  <div className="section-title">事件时间线</div>
                  <div className="section-copy">抽取事件与模拟事件共用一条时间面板。</div>
                </div>
              </div>
              <div className="section-body timeline">
                {timeline.length ? (
                  timeline.map((event) => (
                    <div className="timeline-item" key={event.id}>
                      <div className="timeline-mark">{event.happened_at_label ?? event.event_code}</div>
                      <div className="timeline-card">
                        <strong>{event.title}</strong>
                        <span className="muted">{event.description}</span>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="empty-state">还没有时间线数据。</div>
                )}
              </div>
            </motion.section>

            <motion.section
              className="section"
              initial={{ opacity: 0, y: 28 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2, duration: 0.45 }}
            >
              <div className="section-head">
                <div>
                  <div className="section-title">模拟结果</div>
                  <div className="section-copy">最小版本展示 run、state 与 simulated events。</div>
                </div>
              </div>
              <div className="section-body">
                {simulation ? (
                  <div className="stack">
                    <div className="mini-grid">
                      <div className="list-row">
                        <strong>{simulation.run.run_name}</strong>
                        <small>
                          {simulation.run.current_round} / {simulation.run.max_rounds} rounds
                        </small>
                      </div>
                      <div className="list-row">
                        <strong>{String(simulation.run.summary_json.total_events ?? 0)} events</strong>
                        <small>current simulation summary</small>
                      </div>
                    </div>
                    <div className="list">
                      {simulation.events.slice(0, 8).map((event) => (
                        <div className="list-row" key={event.id}>
                          <strong>{event.title}</strong>
                          <small>
                            {event.happened_at_label} / {String(event.payload_json.actor_role ?? "unknown")}
                          </small>
                          <span className="muted">{event.description}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="empty-state">先运行一次模拟。</div>
                )}
              </div>
            </motion.section>
          </div>

          <div className="stack">
            <motion.section
              className="section"
              initial={{ opacity: 0, x: 24 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.12, duration: 0.45 }}
            >
              <div className="section-head">
                <div>
                  <div className="section-title">Agent 控制台</div>
                  <div className="section-copy">角色目标、信念与动作空间。</div>
                </div>
              </div>
              <div className="section-body list">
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
            </motion.section>

            <motion.section
              className="section"
              initial={{ opacity: 0, x: 24 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.18, duration: 0.45 }}
            >
              <div className="section-head">
                <div>
                  <div className="section-title">干预实验</div>
                  <div className="section-copy">基于当前 simulation run 直接重推演。</div>
                </div>
              </div>
              <div className="section-body control-grid">
                <input
                  value={interventionTitle}
                  onChange={(event) => setInterventionTitle(event.target.value)}
                  placeholder="干预标题"
                />
                <textarea
                  value={interventionText}
                  onChange={(event) => setInterventionText(event.target.value)}
                  placeholder="输入干预说明"
                />
                <button
                  className="primary-btn"
                  onClick={() => void handleIntervention()}
                  type="button"
                  disabled={!simulation}
                >
                  应用干预并重新推演
                </button>
              </div>
            </motion.section>

            <motion.section
              className="section"
              initial={{ opacity: 0, x: 24 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.24, duration: 0.45 }}
            >
              <div className="section-head">
                <div>
                  <div className="section-title">分支记录</div>
                  <div className="section-copy">当前只展示 branch metadata 与 intervention 绑定。</div>
                </div>
              </div>
              <div className="section-body list">
                {branches.length ? (
                  branches.map((branch) => (
                    <div className="list-row" key={branch.id}>
                      <strong>{branch.branch_name}</strong>
                      <small>
                        round {branch.trigger_round_no} / probability {branch.probability_score ?? "-"}
                      </small>
                      <span className="muted">{branch.trigger_reason}</span>
                    </div>
                  ))
                ) : (
                  <div className="empty-state">还没有分支。</div>
                )}
              </div>
            </motion.section>

            <motion.section
              className="section"
              initial={{ opacity: 0, x: 24 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.3, duration: 0.45 }}
            >
              <div className="section-head">
                <div>
                  <div className="section-title">Interventions</div>
                  <div className="section-copy">可见当前干预状态与绑定 branch。</div>
                </div>
              </div>
              <div className="section-body list">
                {interventions.length ? (
                  interventions.map((item) => (
                    <div className="list-row" key={item.id}>
                      <strong>{item.title}</strong>
                      <small>
                        {item.intervention_type} / round {item.target_round_no ?? "-"}
                      </small>
                      <span className="muted">{item.status}</span>
                    </div>
                  ))
                ) : (
                  <div className="empty-state">还没有 intervention。</div>
                )}
              </div>
            </motion.section>
          </div>
        </div>
      </main>
    </div>
  );
}
