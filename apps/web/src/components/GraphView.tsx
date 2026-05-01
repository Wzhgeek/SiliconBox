"use client";

import { useEffect, useMemo, useRef } from "react";
import { Loader2, Network } from "lucide-react";
import cytoscape from "cytoscape";
import coseBilkent from "cytoscape-cose-bilkent";
import type cytoscapeType from "cytoscape";

cytoscape.use(coseBilkent);
import { type GraphData, type GraphNode, type GraphEdge } from "@/lib/api";
import { cn, truncateText } from "@/lib/utils";
import { useTheme } from "@/components/theme/ThemeProvider";

/** 实体类型 → 颜色映射（尽量保持和 Next 版本一致的视觉风格） */
const COLOR_MAP: Record<string, string> = {
  person: "#6366f1",
  org: "#22c55e",
  place: "#f59e0b",
  event: "#ef4444",
  evidence: "#8b5cf6",
  resource: "#06b6d4",
};

/** 统一字体栈：英文 Inter，中文回落到苹方 / 微软雅黑 / 系统字体 */
const GRAPH_FONT_FAMILY =
  '"Inter", "PingFang SC", "Microsoft YaHei", "Helvetica Neue", system-ui, -apple-system, sans-serif';

/** 不同语义节点的字号差异：事件类节点稍大一些以突出 */
function nodeFontSize(ele: cytoscapeType.NodeSingular): number {
  const t = String(ele.data("type") ?? "");
  if (t === "event") return 13;
  return 12;
}

/** 主题相关的图谱样式 */
function buildGraphStylesheet(isDark: boolean): cytoscapeType.StylesheetStyle[] {
  const nodeLabelColor = isDark ? "#e2e8f0" : "#1e293b"; // slate-200 / slate-800
  const nodeLabelOutline = isDark ? "#0b0b13" : "#ffffff";
  const nodeBorder = isDark ? "#2a2a3e" : "#cbd5e1"; // dark / slate-300
  const edgeLine = isDark ? "#3a3a5e" : "#94a3b8"; // dark / slate-400
  const edgeArrow = isDark ? "#5b5b85" : "#64748b"; // 比线略亮 / slate-500
  const edgeLabelColor = isDark ? "#cbd5e1" : "#475569"; // slate-300 / slate-600
  const edgeLabelOutline = isDark ? "#0b0b13" : "#ffffff";
  const selectedBorder = isDark ? "#818cf8" : "#6366f1"; // indigo-400 / indigo-500

  return [
    {
      selector: "node",
      style: {
        label: "data(shortLabel)",
        "text-valign": "bottom",
        "text-margin-y": 6,
        "font-family": GRAPH_FONT_FAMILY,
        "font-size": nodeFontSize as unknown as number,
        "font-weight": 500,
        color: nodeLabelColor,
        "text-outline-width": 2,
        "text-outline-color": nodeLabelOutline,
        "text-outline-opacity": 0.9,
        "text-wrap": "wrap",
        "text-max-width": "96px",
        "min-zoomed-font-size": 8,
        "background-color": (ele: cytoscapeType.NodeSingular) =>
          COLOR_MAP[ele.data("type")] || "#6366f1",
        width: 36,
        height: 36,
        "border-width": 2,
        "border-color": nodeBorder,
      },
    },
    {
      selector: "edge",
      style: {
        width: 2,
        "line-color": edgeLine,
        "target-arrow-color": edgeArrow,
        "target-arrow-shape": "triangle",
        "curve-style": "bezier",
        label: "data(shortLabel)",
        "font-family": GRAPH_FONT_FAMILY,
        "font-size": 10,
        "font-weight": 500,
        color: edgeLabelColor,
        "text-outline-width": 1.5,
        "text-outline-color": edgeLabelOutline,
        "text-outline-opacity": 0.95,
        "text-rotation": "autorotate",
        "text-wrap": "wrap",
        "text-max-width": "84px",
        "text-background-padding": "1px",
        "min-zoomed-font-size": 7,
      },
    },
    {
      selector: "node:selected",
      style: {
        "border-width": 3,
        "border-color": selectedBorder,
        "overlay-opacity": 0.1,
      },
    },
  ];
}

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
  layoutKey,
  staggerMs = 0,
}: {
  graph: GraphData | null;
  onTapNode?: (node: TappedNode) => void;
  /** 内嵌在分栏/历史回放中：去掉大标题并降低最小高度，避免与侧栏重叠 */
  compact?: boolean;
  /** Tab 切换等场景下容器曾不可见时，递增以触发 cy.resize + fit */
  repaintKey?: number;
  /**
   * 轮次/运行切换时传入稳定键（如 `${runId}:${round}`）。变化时会清空节点坐标缓存并强制重新布局，
   * 避免从大轮次切回小轮次时仍沿用旧坐标，出现「视觉上孤立、无连线」的假象。
   */
  layoutKey?: string | number;
  /** >0 时新节点逐个淡入动画（毫秒间隔），0 表示一次性全部出现 */
  staggerMs?: number;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<cytoscapeType.Core | null>(null);
  const positionsRef = useRef<Map<string, cytoscapeType.Position>>(new Map());
  const initializedRef = useRef(false);
  const lastLayoutKeyRef = useRef<string | null>(null);
  const { theme } = useTheme();
  const isDark = theme === "dark";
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
      style: buildGraphStylesheet(
        document.documentElement.classList.contains("dark"),
      ) as cytoscapeType.StylesheetStyle[],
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

    if (layoutKey !== undefined) {
      const k = String(layoutKey);
      if (lastLayoutKeyRef.current !== k) {
        lastLayoutKeyRef.current = k;
        positionsRef.current.clear();
        initializedRef.current = false;
      }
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
      if (!newNodeIds.has(String(n.id()))) {
        positionsRef.current.delete(String(n.id()));
        n.remove();
      }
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
    cy.nodes().forEach((n) => {
      validNodeIds.add(String(n.id()));
    });
    nodesToAdd.forEach((n) => {
      validNodeIds.add(String(n.data?.id ?? ""));
    });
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

      /* ── 分簇淡入动画 ── */
      /* 将每条新边与它的两个端点节点组成一个"簇"，同一簇的元素同时淡入。
         这样可以避免节点已显示但边还未显示的"孤立点"问题。 */
      if (staggerMs > 0 && (nodesToAdd.length > 1 || (nodesToAdd.length === 1 && edgesToAdd.length > 0))) {
        const newNodeEls = nodesToAdd.map((n) => cy.getElementById(n.data.id)).filter((n) => n.length > 0);
        newNodeEls.forEach((n) => n.style({ opacity: 0, "border-opacity": 0 }));
        const newEdgeEls = edgesToAdd.map((e) => cy.getElementById(e.data.id)).filter((e) => e.length > 0);
        newEdgeEls.forEach((e) => e.style({ opacity: 0 }));

        // Build groups: each edge + its source/target nodes that are also new
        const newElsById = new Map<string, cytoscapeType.NodeSingular | cytoscapeType.EdgeSingular>();
        for (const el of [...newNodeEls, ...newEdgeEls]) {
          newElsById.set(String(el.id()), el);
        }
        const groups: (cytoscapeType.NodeSingular | cytoscapeType.EdgeSingular)[][] = [];
        const groupedEdgeIds = new Set<string>();
        for (const edge of newEdgeEls) {
          const src = edge.data("source");
          const tgt = edge.data("target");
          const group: (cytoscapeType.NodeSingular | cytoscapeType.EdgeSingular)[] = [edge];
          if (newElsById.has(src)) group.push(newElsById.get(src)!);
          if (newElsById.has(tgt)) group.push(newElsById.get(tgt)!);
          groups.push(group);
          groupedEdgeIds.add(String(edge.id()));
        }
        // Remaining nodes that aren't connected to any new edge
        const lonelyNodes = newNodeEls.filter((n) => !groupedEdgeIds.has(n?.id?.() ?? ""));
        for (const n of lonelyNodes) {
          groups.push([n]);
        }

        // Stagger each group, keeping all elements within a group together
        groups.forEach((group, i) => {
          setTimeout(() => {
            for (const item of group) {
              item.animate(
                { style: { opacity: 1, "border-opacity": 1 } },
                { duration: 250, easing: "ease-out" },
              );
            }
          }, i * staggerMs);
        });
      }
    } else if (removedNodeCount > 0 || removedEdgeCount > 0) {
      // 未传 layoutKey 时：拓扑收缩仅做淡入淡出；若仍误用旧坐标，下面在 layoutKey 分支已强制重布局。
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
  }, [graph, elements, layoutKey]);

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

  // 主题切换时实时刷新 Cytoscape 样式（避免日间模式下浅色文字+白底无法阅读）
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    try {
      const sheet = buildGraphStylesheet(isDark) as cytoscapeType.StylesheetStyle[];
      // cytoscape v3：cy.style(sheet) 设置后无需 update()
      cy.style(sheet);
    } catch {
      /* ignore */
    }
  }, [isDark]);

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
