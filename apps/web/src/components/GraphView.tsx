"use client";

import { useCallback, useState } from "react";
import { Network } from "lucide-react";
import { api, type EntityItem, type GraphData } from "@/lib/api";

/** 实体类型 → 颜色映射 */
const COLOR_MAP: Record<string, string> = {
  person: "#6366f1", org: "#22c55e", place: "#f59e0b",
  event: "#ef4444", evidence: "#8b5cf6", resource: "#06b6d4",
};

/** 实体类型中文标签 */
const TYPE_LABEL: Record<string, string> = {
  person: "人物", org: "组织", place: "地点",
  event: "事件", evidence: "证据", resource: "资源",
};

interface Props {
  projectId: string;
  /** 点击节点时回调，用于打开实体详情 */
  onSelectEntity?: (entity: EntityItem) => void;
}

export default function GraphView({ projectId, onSelectEntity }: Props) {
  const [stats, setStats] = useState<{ node_count: number; edge_count: number } | null>(null);

  const containerRef = useCallback(
    (node: HTMLDivElement | null) => {
      if (!node) return;
      let destroyed = false;

      (async () => {
        const [graphData, cytoscape] = await Promise.all([
          api.getGraph(projectId),
          import("cytoscape").then((m) => m.default),
        ]);
        if (destroyed) return;
        setStats(graphData.stats);

        const cy = cytoscape({
          container: node,
          elements: [
            ...graphData.nodes.map((n) => ({
              data: { id: n.id, label: n.label, type: n.type, attrs: n.attrs },
            })),
            ...graphData.edges.map((e) => ({
              data: { id: e.id, source: e.source, target: e.target, label: e.type, weight: e.weight },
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
                width: 36,
                height: 36,
                "border-width": 2,
                "border-color": "#2a2a3e",
              },
            },
            {
              selector: "edge",
              style: {
                width: 2,
                "line-color": "#3a3a5e",
                "target-arrow-color": "#3a3a5e",
                "target-arrow-shape": "triangle" as const,
                "curve-style": "bezier" as const,
                label: "data(label)",
                "font-size": 9,
                color: "#6668a0",
                "text-rotation": "autorotate" as const,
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

        /* 点击节点 → 触发实体详情 */
        if (onSelectEntity) {
          cy.on("tap", "node", async (evt) => {
            const nodeId = evt.target.id();
            try {
              const entities = await api.listEntities(projectId);
              const entity = entities.find((e) => e.id === nodeId);
              if (entity) onSelectEntity(entity);
            } catch { /* 静默 */ }
          });
        }

        return () => { cy.destroy(); };
      })();

      return () => { destroyed = true; };
    },
    [projectId, onSelectEntity],
  );

  return (
    <div className="h-full flex flex-col">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <Network className="w-5 h-5 text-[var(--accent)]" />
          世界图谱
        </h2>
        {stats && (
          <div className="flex items-center gap-4 text-xs text-[var(--text-muted)]">
            <span>{stats.node_count} 个实体</span>
            <span>{stats.edge_count} 条关系</span>
            <div className="flex items-center gap-2">
              {Object.entries(COLOR_MAP).map(([type, color]) => (
                <span key={type} className="flex items-center gap-1">
                  <span className="w-2.5 h-2.5 rounded-full inline-block" style={{ backgroundColor: color }} />
                  {TYPE_LABEL[type] || type}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
      <div ref={containerRef} className="flex-1 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] min-h-[400px]" />
    </div>
  );
}
