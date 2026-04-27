"use client";

import { useEffect, useMemo, useRef } from "react";
import { Loader2, Network } from "lucide-react";
import cytoscape from "cytoscape";
import coseBilkent from "cytoscape-cose-bilkent";
import type cytoscapeType from "cytoscape";

cytoscape.use(coseBilkent);
import { type GraphData, type GraphNode, type GraphEdge } from "@/lib/api";
import { cn, truncateText } from "@/lib/utils";

/** 实体类型 → 颜色映射（尽量保持和 Next 版本一致的视觉风格） */
const COLOR_MAP: Record<string, string> = {
  person: "#6366f1",
  org: "#22c55e",
  place: "#f59e0b",
  event: "#ef4444",
  evidence: "#8b5cf6",
  resource: "#06b6d4",
};

const TYPE_LABEL: Record<string, string> = {
  person: "人物",
  org: "组织",
  place: "地点",
  event: "事件",
  evidence: "证据",
  resource: "资源",
};

function toNode(n: GraphNode) {
  return {
    data: {
      id: n.id,
      label: n.label,
      shortLabel: truncateText(n.label, 18),
      type: n.type,
      attrs: n.attrs,
    },
  };
}

function toEdge(e: GraphEdge) {
  return {
    data: {
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.type,
      shortLabel: truncateText(e.type, 16),
      weight: e.weight ?? null,
    },
  };
}

export type TappedNode = { id: string; type: string; label: string; attrs: Record<string, unknown> };

export default function GraphView({
  graph,
  onTapNode,
  compact = false,
  repaintKey,
  staggerMs = 0,
}: {
  graph: GraphData | null;
  onTapNode?: (node: TappedNode) => void;
  /** 内嵌在分栏/历史回放中：去掉大标题并降低最小高度，避免与侧栏重叠 */
  compact?: boolean;
  /** Tab 切换等场景下容器曾不可见时，递增以触发 cy.resize + fit */
  repaintKey?: number;
  /** >0 时新节点逐个淡入动画（毫秒间隔），0 表示一次性全部出现 */
  staggerMs?: number;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<cytoscapeType.Core | null>(null);
  const positionsRef = useRef<Map<string, cytoscapeType.Position>>(new Map());
  const initializedRef = useRef(false);
  const stats = useMemo(() => {
    if (!graph) return null;
    const s = graph.stats ?? {};
    return {
      node_count: Number((s as Record<string, number>).node_count ?? (s as Record<string, number>).nodes ?? 0),
      edge_count: Number((s as Record<string, number>).edge_count ?? (s as Record<string, number>).edges ?? 0),
    };
  }, [graph]);

  const elements = useMemo(() => {
    if (!graph) return [];
    return [...graph.nodes.map(toNode), ...graph.edges.map(toEdge)];
  }, [graph]);

  useEffect(() => {
    if (!containerRef.current) return;
    if (cyRef.current) return;

    const cy = cytoscape({
      container: containerRef.current,
      elements: [],
      style: [
        {
          selector: "node",
          style: {
            label: "data(shortLabel)",
            "text-valign": "bottom",
            "text-margin-y": 6,
            "font-size": 11,
            color: "#e4e4ef",
            "text-wrap": "wrap",
            "text-max-width": "80px",
            "min-zoomed-font-size": "8px",
            "background-color": (ele: cytoscapeType.NodeSingular) => COLOR_MAP[ele.data("type")] || "#6366f1",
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
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            label: "data(shortLabel)",
            "font-size": 9,
            color: "#6668a0",
            "text-rotation": "autorotate",
            "text-wrap": "wrap",
            "text-max-width": "70px",
            "min-zoomed-font-size": "7px",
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
    });

    cy.on("dragfree", "node", (evt) => {
      const n = evt.target as cytoscapeType.NodeSingular;
      positionsRef.current.set(String(n.id()), n.position());
    });
    cy.on("position", "node", (evt) => {
      const n = evt.target as cytoscapeType.NodeSingular;
      positionsRef.current.set(String(n.id()), n.position());
    });

    cyRef.current = cy;

    // Ensure the graph repaints when container size changes (tabs/scroll/side panels).
    const el = containerRef.current;
    const ro =
      typeof ResizeObserver !== "undefined"
        ? new ResizeObserver(() => {
            try {
              cy.resize();
              cy.fit(undefined, 40);
            } catch {
              /* ignore */
            }
          })
        : null;
    ro?.observe(el);

    return () => {
      ro?.disconnect();
      cy.destroy();
      cyRef.current = null;
    };
  }, []);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    if (!graph) {
      cy.elements().remove();
      initializedRef.current = false;
      return;
    }

    const newNodeIds = new Set(graph.nodes.map((n) => String(n.id)));
    const newEdgeIds = new Set(graph.edges.map((e) => String(e.id)));

    const existingNodes = cy.nodes();
    const existingEdges = cy.edges();
    const existingNodeIds = new Set(existingNodes.map((n) => String(n.id())));
    const existingEdgeIds = new Set(existingEdges.map((e) => String(e.id())));
    const removedNodeCount = Array.from(existingNodeIds).filter((id) => !newNodeIds.has(id)).length;
    const removedEdgeCount = Array.from(existingEdgeIds).filter((id) => !newEdgeIds.has(id)).length;

    // Remove elements that no longer exist.
    for (const n of existingNodes) {
      if (!newNodeIds.has(String(n.id()))) n.remove();
    }
    for (const e of existingEdges) {
      if (!newEdgeIds.has(String(e.id()))) e.remove();
    }

    // Add new elements (nodes first, then edges — but filter edges whose
    // source/target nodes don't exist in the graph to prevent Cytoscape from
    // crashing with "Can not create edge ... with nonexistant target").
    const nodesToAdd = graph.nodes.filter((n) => !existingNodeIds.has(String(n.id))).map(toNode);
    if (nodesToAdd.length > 0) cy.add(nodesToAdd);
    // Build the set of all known node IDs to validate edges against.
    const validNodeIds = new Set<string>();
    cy.nodes().forEach((n) => validNodeIds.add(String(n.id())));
    nodesToAdd.forEach((n) => validNodeIds.add(String(n.data?.id ?? "")));
    const edgesToAdd = graph.edges
      .filter((e) => !existingEdgeIds.has(String(e.id)))
      .filter((e) => validNodeIds.has(String(e.source)) && validNodeIds.has(String(e.target)))
      .map(toEdge);
    if (edgesToAdd.length > 0) cy.add(edgesToAdd);

    // Restore stable positions for known nodes.
    cy.nodes().forEach((n) => {
      const pos = positionsRef.current.get(String(n.id()));
      if (pos) n.position(pos);
    });

    const first = !initializedRef.current;
    const hasNewNodes = nodesToAdd.length > 0;
    const totalNodes = cy.nodes().length;

    // Large graphs (>200 nodes): suppress auto-layout, only position new nodes incrementally
    if (totalNodes > 200) {
      if (hasNewNodes) {
        initializedRef.current = true;
        const layout = cy.layout({
          name: "cose-bilkent",
          idealEdgeLength: 80,
          nodeRepulsion: 6000,
          gravity: 0.3,
          numIter: 500,
          tile: false,
          fit: true,
        } as cytoscapeType.LayoutOptions);
        layout.run();
        cy.nodes().forEach((n) => {
          positionsRef.current.set(String(n.id()), n.position());
        });
      }
    } else if (first || hasNewNodes) {
      initializedRef.current = true;
      // cose-bilkent provides better layout quality than cose
      const layout = cy.layout({
        name: "cose-bilkent",
        idealEdgeLength: 100,
        nodeRepulsion: 4500,
        gravity: 0.25,
        numIter: 2500,
        tile: true,
        fit: true,
      } as cytoscapeType.LayoutOptions);
      layout.run();
      cy.nodes().forEach((n) => {
        positionsRef.current.set(String(n.id()), n.position());
      });

      /* ── 逐节点淡入动画 ── */
      if (staggerMs > 0 && (nodesToAdd.length > 1 || (nodesToAdd.length === 1 && edgesToAdd.length > 0))) {
        const newNodes = nodesToAdd.map((n) => cy.getElementById(n.data.id)).filter((n) => n.length > 0);
        newNodes.forEach((n) => n.style({ opacity: 0, "border-opacity": 0 }));
        const newEdges = edgesToAdd.map((e) => cy.getElementById(e.data.id)).filter((e) => e.length > 0);
        newEdges.forEach((e) => e.style({ opacity: 0 }));
        const allItems = [...newNodes, ...newEdges];
        allItems.forEach((item, i) => {
          setTimeout(() => {
            item.animate(
              { style: { opacity: 1, "border-opacity": 1 } },
              { duration: 250, easing: "ease-out" },
            );
          }, i * staggerMs);
        });
      }
    } else if (removedNodeCount > 0 || removedEdgeCount > 0) {
      // 回退到更小轮次时，给保留元素一个轻量过渡，避免“硬切”。
      const remainNodes = cy.nodes();
      const remainEdges = cy.edges();
      remainNodes.style({ opacity: 0.18, "border-opacity": 0.2 });
      remainEdges.style({ opacity: 0.12 });
      remainNodes.animate(
        { style: { opacity: 1, "border-opacity": 1 } },
        { duration: 220, easing: "ease-out" },
      );
      remainEdges.animate(
        { style: { opacity: 1 } },
        { duration: 220, easing: "ease-out" },
      );
    }

    // Always resize to avoid "black screen" when container was 0-sized.
    try {
      cy.resize();
    } catch {
      /* ignore */
    }
  }, [graph, elements]);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || repaintKey === undefined) return;
    const t = window.setTimeout(() => {
      try {
        cy.resize();
        cy.fit(undefined, 40);
      } catch {
        /* ignore */
      }
    }, 60);
    return () => clearTimeout(t);
  }, [repaintKey]);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || !onTapNode) return;
    const handler = (evt: cytoscapeType.EventObject) => {
      const data = (evt.target as cytoscapeType.NodeSingular).data() as {
        id?: string;
        type?: string;
        label?: string;
        attrs?: Record<string, unknown>;
      };
      if (!data?.id) return;
      onTapNode({
        id: String(data.id),
        type: String(data.type ?? ""),
        label: String(data.label ?? ""),
        attrs: (data.attrs as Record<string, unknown>) ?? {},
      });
    };
    cy.on("tap", "node", handler);
    return () => {
      cy.off("tap", "node", handler);
    };
  }, [onTapNode]);

  return (
    <div className={cn("h-full min-h-0 flex flex-col", compact && "min-h-0")}>
      {!compact && (
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <Network className="w-5 h-5 text-[var(--accent)]" />
            世界图谱
          </h2>
          {graph === null && (
            <span className="text-xs text-muted-foreground flex items-center gap-2">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-[var(--accent)]" />
              正在加载
            </span>
          )}
          {graph !== null && stats && (
            <div className="flex items-center gap-4 text-xs text-muted-foreground flex-wrap justify-end">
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
      )}

      <div
        className={cn(
          "flex-1 rounded-xl border border-border bg-card min-h-0 relative overflow-hidden",
          compact ? "min-h-[200px]" : "min-h-[420px]",
        )}
      >
        {/* Cytoscape must own this inner container (no React children),
            otherwise cy may clear the DOM and cause React removeChild errors. */}
        <div ref={containerRef} className="absolute inset-0" />

        {graph === null && (
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="text-xs text-muted-foreground flex items-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-[var(--accent)]" />
              获取图谱数据中...
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
