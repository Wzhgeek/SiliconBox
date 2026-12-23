"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Loader2, Network, RotateCcw, X } from "lucide-react";
import cytoscape from "cytoscape";
import coseBilkent from "cytoscape-cose-bilkent";
import type cytoscapeType from "cytoscape";

cytoscape.use(coseBilkent);
import { type GraphData, type GraphNode, type GraphEdge } from "@/lib/api";
import { cn, truncateText } from "@/lib/utils";
import { useTheme } from "@/components/theme/ThemeProvider";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

/** 实体类型 → 颜色映射（尽量保持和 Next 版本一致的视觉风格） */
const COLOR_MAP: Record<string, string> = {
  person: "#6366f1",
  org: "#22c55e",
  place: "#f59e0b",
  event: "#ef4444",
  evidence: "#8b5cf6",
  resource: "#06b6d4",
  order: "#d97706",
  offer: "#2563eb",
  constraint: "#be123c",
  simulation_event: "#e11d48",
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
  const selectedBorder = isDark ? "#60a5fa" : "#2255df";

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
    {
      // 500-node maps stay readable as a map: compact dots and no permanent labels.
      // The selected node's label comes back below, and the detail panel has the full record.
      selector: "node.dense",
      style: {
        label: "",
        width: 18,
        height: 18,
        "border-width": 1.5,
      },
    },
    {
      selector: "node.dense:selected",
      style: {
        label: "data(shortLabel)",
        "font-size": 13,
        "text-max-width": "180px",
        "border-width": 3,
      },
    },
    {
      selector: "edge.dense",
      style: {
        width: 1,
        opacity: 0.32,
        label: "",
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
  order: "订单",
  offer: "方案",
  constraint: "约束",
  simulation_event: "演化事件",
};

/**
 * 根据节点数量选择合适的 cose-bilkent 布局参数。
 * 小图（<= 12）要避免节点挤在中心小区域：
 * - 大幅提高 idealEdgeLength / nodeRepulsion 让节点在世界坐标里散开
 * - 降低 gravity 让多连通分量不变得嵌套
 * - 加大 tilingPadding 让多连通分量之间有充分间隙
 */
function chooseLayoutOptions(nodeCount: number): cytoscapeType.LayoutOptions {
  if (nodeCount <= 12) {
    return {
      name: "cose-bilkent",
      idealEdgeLength: 160,
      nodeRepulsion: 12000,
      gravity: 0.15,
      gravityRange: 2.0,
      gravityCompound: 0.8,
      numIter: 3000,
      tile: true,
      tilingPaddingVertical: 30,
      tilingPaddingHorizontal: 30,
      randomize: true,
      fit: true,
      padding: 40,
      animate: false,
      nestingFactor: 0.1,
    } as cytoscapeType.LayoutOptions;
  }
  if (nodeCount <= 30) {
    return {
      name: "cose-bilkent",
      idealEdgeLength: 130,
      nodeRepulsion: 8000,
      gravity: 0.2,
      numIter: 2500,
      tile: true,
      tilingPaddingVertical: 20,
      tilingPaddingHorizontal: 20,
      randomize: true,
      fit: true,
      padding: 36,
      animate: false,
    } as cytoscapeType.LayoutOptions;
  }
  if (nodeCount <= 200) {
    return {
      name: "cose-bilkent",
      idealEdgeLength: 100,
      nodeRepulsion: 4500,
      gravity: 0.25,
      numIter: 2500,
      tile: true,
      randomize: true,
      fit: true,
      padding: 32,
      animate: false,
    } as cytoscapeType.LayoutOptions;
  }
  // 大图：保持低迭代次数避免卡顿
  return {
    name: "cose-bilkent",
    idealEdgeLength: 44,
    nodeRepulsion: 10000,
    gravity: 0.45,
    numIter: 500,
    tile: false,
    randomize: true,
    fit: true,
    padding: 28,
    animate: false,
  } as cytoscapeType.LayoutOptions;
}

/**
 * 布局运行结束后，在容器 reflow 稳定后再适配：
 * - 先 cy.resize() 让 cytoscape 重读容器尺寸
 * - fit 加大 padding（避免节点标签贴边）
 * - center 保证居中
 */
function fitAndCenter(cy: cytoscapeType.Core, padding = 48) {
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      try {
        cy.resize();
        cy.fit(cy.elements(), padding);
        cy.center();
      } catch {
        /* ignore */
      }
    });
  });
}

/** Hover 卡片中：从 attrs 里抽取的保留字段（不再重复展示为 Properties） */
const RESERVED_ATTR_KEYS = new Set<string>([
  "summary",
  "description",
  "desc",
  "content",
  "created_at",
  "createdAt",
  "created",
  "updated_at",
  "updatedAt",
  "labels",
  "label",
  "name",
  "id",
  "uuid",
]);

/** 将任意时间值转为可读字符串；失败时原样返回。 */
function formatHoverTime(v: unknown): string {
  if (v === null || v === undefined || v === "") return "—";
  const d = new Date(v as string);
  if (Number.isNaN(d.getTime())) return String(v);
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** 将任意 attr 值转为字符串（用于 Properties 行）。 */
function formatHoverValue(v: unknown): string {
  if (v === null || v === undefined || v === "") return "N/A";
  if (typeof v === "object") {
    try {
      return JSON.stringify(v);
    } catch {
      return String(v);
    }
  }
  return String(v);
}

interface HoverState {
  id: string;
  label: string;
  type: string;
  attrs: Record<string, unknown>;
  /** 相对 cy 容器的渲染坐标（px） */
  rx: number;
  ry: number;
}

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

function toEdge(e: GraphEdge, showLabel = true) {
  return {
    data: {
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.type,
      shortLabel: showLabel ? truncateText(e.type, 16) : "",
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
  hideEdgeLabels = false,
  showHoverCard = true,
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
  /** 密集关系图默认隐藏边标签；点选节点后在侧栏查看关系文字 */
  hideEdgeLabels?: boolean;
  /** 页面已有节点详情侧栏时可关闭悬停卡片，避免两块详情遮挡图谱 */
  showHoverCard?: boolean;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<cytoscapeType.Core | null>(null);
  const positionsRef = useRef<Map<string, cytoscapeType.Position>>(new Map());
  /** 第一次布局完成后节点坐标的快照：Reset 按钮据此恢复到初始视觉状态。 */
  const initialPositionsRef = useRef<Map<string, cytoscapeType.Position> | null>(null);
  const initializedRef = useRef(false);
  const lastLayoutKeyRef = useRef<string | null>(null);
  const [hovered, setHovered] = useState<HoverState | null>(null);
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
    return [...graph.nodes.map(toNode), ...graph.edges.map((edge) => toEdge(edge, !hideEdgeLabels))];
  }, [graph, hideEdgeLabels]);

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
    // 只有尺寸显著变化时（如 tab 初次打开 0→520、侧边栏折叠）才 refit，
    // 避免滚动条 / 微宽抖动触发 fit 打断用户当前视口。
    const el = containerRef.current;
    let lastW = 0;
    let lastH = 0;
    let roRaf: number | null = null;
    const ro =
      typeof ResizeObserver !== "undefined"
        ? new ResizeObserver(() => {
            if (roRaf !== null) return;
            roRaf = requestAnimationFrame(() => {
              roRaf = null;
              if (!el) return;
              const w = el.clientWidth;
              const h = el.clientHeight;
              if (w <= 0 || h <= 0) return;
              const significant = Math.abs(w - lastW) > 24 || Math.abs(h - lastH) > 24;
              lastW = w;
              lastH = h;
              try {
                cy.resize();
                if (significant) cy.fit(cy.elements(), 48);
              } catch {
                /* ignore */
              }
            });
          })
        : null;
    ro?.observe(el);

    return () => {
      if (roRaf !== null) cancelAnimationFrame(roRaf);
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
        initialPositionsRef.current = null;
        initializedRef.current = false;
      }
    }

    const newNodeIds = new Set(graph.nodes.map((n) => String(n.id)));
    const newEdgeIds = new Set(graph.edges.map((e) => String(e.id)));
    cy.edges().forEach((edge) => {
      edge.data("shortLabel", hideEdgeLabels ? "" : truncateText(String(edge.data("label") ?? ""), 16));
    });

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
      .map((edge) => toEdge(edge, !hideEdgeLabels));
    if (edgesToAdd.length > 0) cy.add(edgesToAdd);

    // Restore stable positions for known nodes.
    cy.nodes().forEach((n) => {
      const pos = positionsRef.current.get(String(n.id()));
      if (pos) n.position(pos);
    });

    const first = !initializedRef.current;
    const hasNewNodes = nodesToAdd.length > 0;
    const totalNodes = cy.nodes().length;
    const dense = totalNodes > 200;
    cy.batch(() => {
      cy.nodes().forEach((n) => {
        n.toggleClass("dense", dense);
      });
      cy.edges().forEach((e) => {
        e.toggleClass("dense", dense);
      });
    });

    // Large graphs (>200 nodes): suppress auto-layout, only position new nodes incrementally
    if (totalNodes > 200) {
      if (hasNewNodes) {
        initializedRef.current = true;
        try { cy.resize(); } catch { /* ignore */ }
        const layout = cy.layout(chooseLayoutOptions(totalNodes));
        layout.run();
        cy.nodes().forEach((n) => {
          positionsRef.current.set(String(n.id()), n.position());
        });
        fitAndCenter(cy, 48);
      }
    } else if (first || hasNewNodes) {
      initializedRef.current = true;
      // 先 resize 确保 cy 拿到当前容器尺寸，避免在 0×0 容器上布局
      try { cy.resize(); } catch { /* ignore */ }
      // 按节点数量选择参数：小图更散开，大图更紧凑
      const layout = cy.layout(chooseLayoutOptions(totalNodes));
      layout.run();
      cy.nodes().forEach((n) => {
        positionsRef.current.set(String(n.id()), n.position());
      });
      // 第一次布局结束后记录初始坐标快照，用于 Reset 按钮恢复
      if (initialPositionsRef.current === null) {
        const snap = new Map<string, cytoscapeType.Position>();
        cy.nodes().forEach((n) => {
          const p = n.position();
          snap.set(String(n.id()), { x: p.x, y: p.y });
        });
        initialPositionsRef.current = snap;
      }
      // 布局运行完毕 → 下两帧容器 reflow 稳定 → 精确 fit + center
      fitAndCenter(cy, 48);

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
  }, [graph, elements, layoutKey, staggerMs, hideEdgeLabels]);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || repaintKey === undefined) return;
    const t = window.setTimeout(() => {
      try {
        cy.resize();
        cy.fit(cy.elements(), 48);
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

  /**
   * Hover 事件：指针进入节点时弹出知识卡片；离开 / 拖动 / 视口变动时关闭。
   * 这里只更新 React state，不干预 tap 事件——因此「点击人物节点提升为 Agent」的
   * 业务逻辑继续生效，互不冲突。
   */
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    if (!showHoverCard) {
      setHovered(null);
      return;
    }
    const onOver = (evt: cytoscapeType.EventObject) => {
      const node = evt.target as cytoscapeType.NodeSingular;
      const data = node.data() as {
        id?: string;
        type?: string;
        label?: string;
        attrs?: Record<string, unknown>;
      };
      if (!data?.id) return;
      const rp = node.renderedPosition();
      setHovered({
        id: String(data.id),
        type: String(data.type ?? ""),
        label: String(data.label ?? ""),
        attrs: (data.attrs as Record<string, unknown>) ?? {},
        rx: rp.x,
        ry: rp.y,
      });
    };
    const onOut = () => setHovered(null);
    const onViewport = () => setHovered(null);
    cy.on("mouseover", "node", onOver);
    cy.on("mouseout", "node", onOut);
    cy.on("drag", "node", onOut);
    cy.on("viewport", onViewport);
    return () => {
      cy.off("mouseover", "node", onOver);
      cy.off("mouseout", "node", onOut);
      cy.off("drag", "node", onOut);
      cy.off("viewport", onViewport);
    };
  }, [showHoverCard]);

  /**
   * 复位视图：若已有初始坐标快照，则把所有已知节点恢复到初始位置（新增节点保留当前位置），
   * 然后居中 + 适配；否则仅做 fit。
   */
  const handleReset = useCallback(() => {
    const cy = cyRef.current;
    if (!cy) return;
    setHovered(null);
    const snap = initialPositionsRef.current;
    if (snap && snap.size > 0) {
      cy.batch(() => {
        cy.nodes().forEach((n) => {
          const p = snap.get(String(n.id()));
          if (p) {
            n.position({ x: p.x, y: p.y });
            positionsRef.current.set(String(n.id()), { x: p.x, y: p.y });
          }
        });
      });
    }
    try {
      cy.resize();
      cy.fit(cy.elements(), 48);
      cy.center();
    } catch {
      /* ignore */
    }
  }, []);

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
              {graph.nodes.length > 200 ? <span>点选节点查看标签</span> : null}
              <div className="flex items-center gap-2">
                {Object.entries(COLOR_MAP).map(([type, color]) => (
                  <span key={type} className="flex items-center gap-1">
                    <span className="w-2.5 h-2.5 rounded-full inline-block" style={{ backgroundColor: color }} />
                    {TYPE_LABEL[type] || type}
                  </span>
                ))}
              </div>
              <span className="mx-1 h-3 w-px bg-border" aria-hidden />
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleReset}
                title="复位视图：回到初始展示状态"
                className="h-7 px-2 text-[11px] gap-1"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                复位视图
              </Button>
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

        {/* compact 模式无外部标题行，复位按钮浮在右上角 */}
        {compact && graph !== null && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleReset}
            title="复位视图"
            className="absolute top-2 right-2 z-10 h-7 w-7 p-0 bg-card/90 backdrop-blur"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </Button>
        )}

        {showHoverCard && hovered && (
          <GraphHoverCard hovered={hovered} container={containerRef.current} onClose={() => setHovered(null)} />
        )}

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

/**
 * 节点悬停知识卡片：结构参考产品规范的 Node Details 面板。
 * - 位置跟随节点渲染坐标，越界时自动换到左侧 / 顶部。
 * - pointer-events: none 防止触发 mouseout 抖动。
 */
function GraphHoverCard({
  hovered,
  container,
  onClose,
}: {
  hovered: HoverState;
  container: HTMLDivElement | null;
  onClose: () => void;
}) {
  const CARD_W = 300;
  const CARD_MAX_H = 420;
  const OFFSET = 18;
  const cw = container?.clientWidth ?? 0;
  const ch = container?.clientHeight ?? 0;
  // 优先右下；若超出容器则翻转到左 / 上
  let left = hovered.rx + OFFSET;
  if (left + CARD_W + 12 > cw) left = hovered.rx - OFFSET - CARD_W;
  if (left < 8) left = 8;
  let top = hovered.ry + OFFSET;
  if (top + CARD_MAX_H + 12 > ch) top = Math.max(8, ch - CARD_MAX_H - 12);
  if (top < 8) top = 8;

  const typeLabel = TYPE_LABEL[hovered.type] || hovered.type || "节点";
  const typeColor = COLOR_MAP[hovered.type] || "#6366f1";
  const attrs = hovered.attrs || {};
  const summary =
    (attrs.summary as string | undefined) ||
    (attrs.description as string | undefined) ||
    (attrs.desc as string | undefined) ||
    "";
  const createdRaw = attrs.created_at ?? attrs.createdAt ?? attrs.created;
  const propEntries = Object.entries(attrs).filter(([k]) => !RESERVED_ATTR_KEYS.has(k));

  return (
    <div
      role="tooltip"
      className="pointer-events-none absolute z-20 rounded-xl border border-border bg-popover text-popover-foreground shadow-lg animate-in fade-in-0 zoom-in-95 duration-100"
      style={{ left, top, width: CARD_W, maxHeight: CARD_MAX_H }}
    >
      <div className="flex items-start justify-between gap-2 px-4 pt-3 pb-2 border-b border-border">
        <div className="text-sm font-semibold">节点详情</div>
        <div className="flex items-center gap-1.5">
          <Badge
            variant="secondary"
            className="px-2 py-0 text-[10px] font-medium text-white border-transparent"
            style={{ backgroundColor: typeColor }}
          >
            {typeLabel}
          </Badge>
          <button
            type="button"
            onClick={onClose}
            className="rounded-sm text-muted-foreground hover:text-foreground opacity-60"
            tabIndex={-1}
            aria-hidden
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="px-4 py-3 space-y-3 overflow-y-auto" style={{ maxHeight: CARD_MAX_H - 56 }}>
        <HoverField label="Name" value={hovered.label || "—"} mono={false} />
        <HoverField label="UUID" value={hovered.id} mono />
        <HoverField label="Created" value={formatHoverTime(createdRaw)} mono={false} />

        {propEntries.length > 0 && (
          <div className="pt-2 border-t border-border/70">
            <div className="text-[11px] font-semibold text-muted-foreground mb-1.5">Properties</div>
            <div className="space-y-1">
              {propEntries.slice(0, 12).map(([k, v]) => (
                <div key={k} className="grid grid-cols-[90px_1fr] gap-2 text-[11.5px] leading-snug">
                  <div className="text-muted-foreground truncate" title={k}>{k}:</div>
                  <div className="text-foreground break-words">{formatHoverValue(v)}</div>
                </div>
              ))}
              {propEntries.length > 12 && (
                <div className="text-[11px] text-muted-foreground">… 另有 {propEntries.length - 12} 项</div>
              )}
            </div>
          </div>
        )}

        {summary && (
          <div className="pt-2 border-t border-border/70">
            <div className="text-[11px] font-semibold text-muted-foreground mb-1.5">Summary</div>
            <div className="text-[12px] leading-relaxed text-foreground/90 whitespace-pre-wrap break-words line-clamp-6">
              {summary}
            </div>
          </div>
        )}

        <div className="pt-2 border-t border-border/70">
          <div className="text-[11px] font-semibold text-muted-foreground mb-1.5">Labels</div>
          <div className="flex flex-wrap gap-1.5">
            <Badge variant="outline" className="text-[10px] font-medium px-2 py-0">实体</Badge>
            <Badge variant="outline" className="text-[10px] font-medium px-2 py-0">{typeLabel}</Badge>
          </div>
        </div>
      </div>
    </div>
  );
}

function HoverField({ label, value, mono }: { label: string; value: string; mono: boolean }) {
  return (
    <div className="grid grid-cols-[72px_1fr] gap-2 text-[11.5px] leading-snug">
      <div className="text-muted-foreground">{label}:</div>
      <div className={cn("text-foreground break-words", mono && "font-mono text-[11px]")}>{value}</div>
    </div>
  );
}
