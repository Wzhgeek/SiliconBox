"use client";

import { useCallback, useState } from "react";
import { Network, ChevronLeft, ChevronRight, Plus, RefreshCw, Loader2, X, Trash2 } from "lucide-react";
import { api, type EntityItem, type GraphData, type GraphNode, type GraphEdge } from "@/lib/api";

/** 实体类型 → 颜色映射 */
const COLOR_MAP: Record<string, string> = {
  person: "#6366f1", org: "#22c55e", place: "#f59e0b",
  event: "#ef4444", evidence: "#8b5cf6", resource: "#06b6d4",
  simulation_event: "#f97316",
};

/** 实体类型中文标签 */
const TYPE_LABEL: Record<string, string> = {
  person: "人物", org: "组织", place: "地点",
  event: "事件", evidence: "证据", resource: "资源",
  simulation_event: "推演事件",
};

interface Props {
  projectId: string;
  /** 推演模式：传入 runId 和 maxRounds 时启用轮次切换 */
  runId?: string | null;
  maxRounds?: number;
  /** 点击节点时回调 */
  onSelectEntity?: (entity: EntityItem) => void;
}

export default function GraphView({ projectId, runId, maxRounds: maxRoundsProp, onSelectEntity }: Props) {
  const [stats, setStats] = useState<{ node_count: number; edge_count: number } | null>(null);
  const [roundNo, setRoundNo] = useState<number | null>(null);
  const [cyRef, setCyRef] = useState<{ destroy: () => void } | null>(null);
  const [actualMaxRounds, setActualMaxRounds] = useState<number | null>(maxRoundsProp ?? null);
  const [showAddNode, setShowAddNode] = useState(false);
  const [showAddEdge, setShowAddEdge] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  /** 同步图谱到 Neo4j */
  const handleSync = async () => {
    setSyncing(true);
    try {
      await api.syncGraph(projectId);
      setRefreshKey((k) => k + 1);
    } catch (err) {
      console.error("同步失败:", err);
    } finally {
      setSyncing(false);
    }
  };

  /** 创建节点后刷新 */
  const handleNodeCreated = () => {
    setShowAddNode(false);
    setRefreshKey((k) => k + 1);
  };

  /** 创建边后刷新 */
  const handleEdgeCreated = () => {
    setShowAddEdge(false);
    setRefreshKey((k) => k + 1);
  };

  /** 获取图谱数据 */
  const fetchGraph = useCallback(async (round: number | null): Promise<GraphData> => {
    if (runId) {
      return round != null
        ? api.getSimulationRoundGraph(projectId, runId, round)
        : api.getSimulationGraph(projectId, runId);
    }
    return api.getGraph(projectId);
  }, [projectId, runId]);

  /** 渲染图谱 */
  const containerRef = useCallback(
    (node: HTMLDivElement | null) => {
      if (!node) return;
      let destroyed = false;

      (async () => {
        const [graphData, cytoscape] = await Promise.all([
          fetchGraph(roundNo),
          import("cytoscape").then((m) => m.default),
        ]);
        if (destroyed) return;
        setStats(graphData.stats);
        // 从 metadata 中获取实际轮数（全量图谱时 round_no 即为最大轮次）
        if (graphData.metadata?.round_no && roundNo === null) {
          setActualMaxRounds(graphData.metadata.round_no as number);
        }

        // 清理旧实例
        cyRef?.destroy();

        const cy = cytoscape({
          container: node,
          elements: [
            ...graphData.nodes.map((n) => ({
              data: { id: n.id, label: n.label, type: n.type, attrs: n.attrs },
            })),
            ...graphData.edges.map((e) => ({
              data: {
                id: e.id, source: e.source, target: e.target,
                label: e.type, weight: e.weight, attrs: e.attrs,
              },
            })),
          ],
          style: [
            {
              selector: "node",
              style: {
                label: "data(label)",
                "text-valign": "bottom" as const,
                "text-margin-y": 6,
                "font-size": 11,
                color: "#e4e4ef",
                "background-color": (ele: cytoscape.NodeSingular) =>
                  COLOR_MAP[ele.data("type")] || "#6366f1",
                width: (ele: cytoscape.NodeSingular) =>
                  ele.data("type") === "simulation_event" ? 28 : 36,
                height: (ele: cytoscape.NodeSingular) =>
                  ele.data("type") === "simulation_event" ? 28 : 36,
                shape: (ele: cytoscape.NodeSingular) =>
                  ele.data("type") === "simulation_event" ? "diamond" : "ellipse",
                "border-width": 2,
                "border-color": "#2a2a3e",
              },
            },
            {
              selector: "edge",
              style: {
                width: 2,
                "line-color": (ele: cytoscape.EdgeSingular) => {
                  const attrs = ele.data("attrs") || {};
                  if (attrs.source_type === "simulation_delta") return "#f59e0b";
                  if (attrs.source_type === "simulation_event") return "#f97316";
                  return "#3a3a5e";
                },
                "target-arrow-color": "#3a3a5e",
                "target-arrow-shape": "triangle" as const,
                "curve-style": "bezier" as const,
                label: "data(label)",
                "font-size": 9,
                color: "#6668a0",
                "text-rotation": "autorotate" as const,
                "line-style": (ele: cytoscape.EdgeSingular) => {
                  const attrs = ele.data("attrs") || {};
                  return attrs.source_type === "simulation_delta" ? "dashed" : "solid";
                },
              },
            },
            {
              selector: "node:selected",
              style: {
                "border-width": 3,
                "border-color": "#818cf8",
                "overlay-opacity": 0.1,
              },
            },
          ],
          layout: { name: "cose", animate: false, padding: 40 },
        });

        setCyRef(cy);

        if (onSelectEntity) {
          cy.on("tap", "node", async (evt) => {
            const nodeId = evt.target.id();
            // 推演事件节点不触发实体详情
            if (String(nodeId).startsWith("event:")) return;
            try {
              const entities = await api.listEntities(projectId);
              const entity = entities.find((e) => e.id === nodeId);
              if (entity) onSelectEntity(entity);
            } catch { /* 静默 */ }
          });
        }
      })();

      return () => { destroyed = true; };
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [projectId, runId, roundNo, onSelectEntity, refreshKey],
  );

  /** 切换轮次 */
  const handleRoundChange = (delta: number) => {
    setRoundNo((prev) => {
      if (prev === null) return 1;
      const next = prev + delta;
      if (next < 1) return 1;
      if (actualMaxRounds && next > actualMaxRounds) return actualMaxRounds;
      return next;
    });
  };

  return (
    <div className="h-full flex flex-col">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <Network className="w-5 h-5 text-[var(--accent)]" />
          {runId ? "推演图谱" : "世界图谱"}
        </h2>
        <div className="flex items-center gap-4 text-xs text-[var(--text-muted)]">
          {/* 管理按钮（仅静态图谱模式） */}
          {!runId && (
            <div className="flex items-center gap-1">
              <button onClick={handleSync} disabled={syncing}
                className="px-2 py-1 rounded flex items-center gap-1 hover:bg-[var(--bg-hover)] transition-colors">
                {syncing ? <Loader2 className="w-3 h-3 animate-spin" /> : <RefreshCw className="w-3 h-3" />} 同步
              </button>
              <button onClick={() => setShowAddNode(true)}
                className="px-2 py-1 rounded flex items-center gap-1 hover:bg-[var(--bg-hover)] transition-colors">
                <Plus className="w-3 h-3" /> 节点
              </button>
              <button onClick={() => setShowAddEdge(true)}
                className="px-2 py-1 rounded flex items-center gap-1 hover:bg-[var(--bg-hover)] transition-colors">
                <Plus className="w-3 h-3" /> 边
              </button>
            </div>
          )}
          {/* 推演模式：轮次切换 */}
          {runId && (
            <div className="flex items-center gap-1">
              <button onClick={() => setRoundNo(null)}
                className={`px-2 py-1 rounded ${roundNo === null ? "bg-[var(--accent)]/20 text-[var(--accent)]" : "hover:bg-[var(--bg-hover)]"}`}>
                全部
              </button>
              <button onClick={() => handleRoundChange(-1)} disabled={roundNo === null || roundNo <= 1}
                className="p-1 rounded hover:bg-[var(--bg-hover)] disabled:opacity-30">
                <ChevronLeft className="w-3.5 h-3.5" />
              </button>
              <span>{roundNo !== null ? `第 ${roundNo} 轮` : ""}</span>
              <button onClick={() => handleRoundChange(1)} disabled={roundNo !== null && actualMaxRounds != null && roundNo >= actualMaxRounds}
                className="p-1 rounded hover:bg-[var(--bg-hover)] disabled:opacity-30">
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
          {stats && (
            <>
              <span>{stats.node_count} 个节点</span>
              <span>{stats.edge_count} 条边</span>
            </>
          )}
          <div className="flex items-center gap-2">
            {Object.entries(COLOR_MAP)
              .filter(([type]) => runId || type !== "simulation_event")
              .map(([type, color]) => (
                <span key={type} className="flex items-center gap-1">
                  <span className="w-2.5 h-2.5 rounded-full inline-block" style={{ backgroundColor: color }} />
                  {TYPE_LABEL[type] || type}
                </span>
              ))}
          </div>
        </div>
      </div>
      <div ref={containerRef} className="flex-1 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] min-h-[400px]" />

      {/* 新增节点弹窗 */}
      {showAddNode && <AddNodeDialog projectId={projectId} onClose={() => setShowAddNode(false)} onCreated={handleNodeCreated} />}
      {/* 新增边弹窗 */}
      {showAddEdge && <AddEdgeDialog projectId={projectId} onClose={() => setShowAddEdge(false)} onCreated={handleEdgeCreated} />}
    </div>
  );
}

/** 新增节点弹窗 */
function AddNodeDialog({ projectId, onClose, onCreated }: {
  projectId: string; onClose: () => void; onCreated: () => void;
}) {
  const [label, setLabel] = useState("");
  const [type, setType] = useState("person");
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!label.trim()) return;
    setSaving(true);
    try {
      await api.createGraphNode(projectId, { label: label.trim(), type });
      onCreated();
    } catch (err) {
      console.error("创建节点失败:", err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50" onClick={onClose}>
      <div className="bg-[var(--bg-card)] border border-[var(--border)] rounded-xl p-6 w-80" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-sm">新增节点</h3>
          <button onClick={onClose} className="text-[var(--text-muted)] hover:text-[var(--text)]"><X className="w-4 h-4" /></button>
        </div>
        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="text-xs text-[var(--text-muted)] block mb-1">名称</label>
            <input value={label} onChange={(e) => setLabel(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm" placeholder="节点名称" />
          </div>
          <div>
            <label className="text-xs text-[var(--text-muted)] block mb-1">类型</label>
            <select value={type} onChange={(e) => setType(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm">
              {Object.entries(TYPE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </div>
          <button type="submit" disabled={saving || !label.trim()}
            className="w-full py-2 rounded-lg bg-[var(--accent)] text-white text-sm font-medium hover:opacity-90 disabled:opacity-50 flex items-center justify-center gap-2">
            {saving && <Loader2 className="w-4 h-4 animate-spin" />} 创建
          </button>
        </form>
      </div>
    </div>
  );
}

/** 新增边弹窗 */
function AddEdgeDialog({ projectId, onClose, onCreated }: {
  projectId: string; onClose: () => void; onCreated: () => void;
}) {
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [type, setType] = useState("related_to");
  const [saving, setSaving] = useState(false);
  const [nodes, setNodes] = useState<{ id: string; label: string }[]>([]);

  // 加载节点列表供选择
  useState(() => {
    api.getGraph(projectId).then((g) => setNodes(g.nodes.map((n) => ({ id: n.id, label: n.label })))).catch(() => {});
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!source || !target) return;
    setSaving(true);
    try {
      await api.createGraphEdge(projectId, { source, target, type });
      onCreated();
    } catch (err) {
      console.error("创建边失败:", err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50" onClick={onClose}>
      <div className="bg-[var(--bg-card)] border border-[var(--border)] rounded-xl p-6 w-80" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-sm">新增边</h3>
          <button onClick={onClose} className="text-[var(--text-muted)] hover:text-[var(--text)]"><X className="w-4 h-4" /></button>
        </div>
        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="text-xs text-[var(--text-muted)] block mb-1">起始节点</label>
            <select value={source} onChange={(e) => setSource(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm">
              <option value="">选择节点</option>
              {nodes.map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs text-[var(--text-muted)] block mb-1">目标节点</label>
            <select value={target} onChange={(e) => setTarget(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm">
              <option value="">选择节点</option>
              {nodes.map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs text-[var(--text-muted)] block mb-1">关系类型</label>
            <input value={type} onChange={(e) => setType(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm" placeholder="related_to" />
          </div>
          <button type="submit" disabled={saving || !source || !target}
            className="w-full py-2 rounded-lg bg-[var(--accent)] text-white text-sm font-medium hover:opacity-90 disabled:opacity-50 flex items-center justify-center gap-2">
            {saving && <Loader2 className="w-4 h-4 animate-spin" />} 创建
          </button>
        </form>
      </div>
    </div>
  );
}
