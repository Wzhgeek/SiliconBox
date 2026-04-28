import { useEffect, useRef } from "react";
import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
// @ts-expect-error: 第三方布局没声明 d.ts
import coseBilkent from "cytoscape-cose-bilkent";
import type { GraphResponse, GraphNode, GraphEdge } from "@/api";
import { cn } from "@/lib/utils";

let registered = false;
function ensureLayouts() {
  if (registered) return;
  cytoscape.use(coseBilkent);
  registered = true;
}

/**
 * Cytoscape 封装。受控数据 + 受控点击事件。
 *
 * 节点配色规则（type 派生）：
 *   person → primary（蓝）
 *   location/place → secondary（绿）
 *   organization/group → tertiary（橙）
 *   event/incident → primary-fixed-dim
 *   其他 → outline
 *
 * 业务背景（notes 5.5）：
 *   GraphView 必须在渲染前过滤 source/target 不存在的边，避免 cytoscape 崩溃。
 */

const TYPE_COLORS: Record<string, string> = {
  person: "#adc6ff",
  location: "#4edea3",
  place: "#4edea3",
  organization: "#ffb786",
  group: "#ffb786",
  event: "#d8e2ff",
  incident: "#d8e2ff",
};

function colorFor(type?: string): string {
  if (!type) return "#8c909f";
  return TYPE_COLORS[type] ?? "#8c909f";
}

export interface GraphCanvasProps {
  graph: GraphResponse;
  onNodeClick?: (node: GraphNode) => void;
  onEdgeClick?: (edge: GraphEdge) => void;
  /** 高亮节点 ID 集合（如刚刚添加的 SSE 预览节点） */
  highlightedNodeIds?: string[];
  className?: string;
  /** 容器最小高度 */
  minHeight?: number;
}

export function GraphCanvas({
  graph,
  onNodeClick,
  onEdgeClick,
  highlightedNodeIds,
  className,
  minHeight = 480,
}: GraphCanvasProps) {
  ensureLayouts();
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const handlersRef = useRef({ onNodeClick, onEdgeClick });

  // 同步最新 handler
  handlersRef.current = { onNodeClick, onEdgeClick };

  // 创建 / 销毁 Cytoscape 实例
  useEffect(() => {
    if (!containerRef.current) return;
    const cy = cytoscape({
      container: containerRef.current,
      style: [
        {
          selector: "node",
          style: {
            "background-color": "data(color)",
            label: "data(label)",
            color: "#e1e2ec",
            "font-family": "Inter, system-ui, sans-serif",
            "font-size": "11px",
            "text-valign": "bottom",
            "text-halign": "center",
            "text-margin-y": 4,
            "text-background-color": "#1d2027",
            "text-background-opacity": 0.85,
            "text-background-padding": "2px",
            "border-width": 1.5,
            "border-color": "#424754",
            width: 28,
            height: 28,
          },
        },
        {
          selector: "node:selected",
          style: {
            "border-color": "#adc6ff",
            "border-width": 3,
          },
        },
        {
          selector: "node.highlighted",
          style: {
            "border-color": "#4edea3",
            "border-width": 3,
            "background-color": "#4edea3",
          },
        },
        {
          selector: "edge",
          style: {
            width: 1,
            "line-color": "#424754",
            "target-arrow-color": "#424754",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            label: "data(label)",
            color: "#8c909f",
            "font-family": "Inter, system-ui, sans-serif",
            "font-size": "9px",
            "text-rotation": "autorotate",
          },
        },
        {
          selector: "edge:selected",
          style: {
            "line-color": "#adc6ff",
            "target-arrow-color": "#adc6ff",
            width: 2,
          },
        },
      ],
      minZoom: 0.2,
      maxZoom: 4,
      wheelSensitivity: 0.2,
    });
    cyRef.current = cy;

    cy.on("tap", "node", (evt) => {
      const data = evt.target.data();
      handlersRef.current.onNodeClick?.(data);
    });
    cy.on("tap", "edge", (evt) => {
      const data = evt.target.data();
      handlersRef.current.onEdgeClick?.(data);
    });

    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, []);

  // 同步 graph 数据
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    const validNodeIds = new Set(graph.nodes.map((n) => n.id));
    const elements: ElementDefinition[] = [
      ...graph.nodes.map((n) => ({
        group: "nodes" as const,
        data: {
          id: n.id,
          label: n.label,
          type: n.type,
          color: colorFor(n.type),
          properties: n.properties,
        },
      })),
      ...graph.edges
        .filter((e) => validNodeIds.has(e.source) && validNodeIds.has(e.target))
        .map((e) => ({
          group: "edges" as const,
          data: {
            id: e.id,
            source: e.source,
            target: e.target,
            label: e.label ?? e.type ?? "",
            type: e.type,
            properties: e.properties,
          },
        })),
    ];
    cy.elements().remove();
    cy.add(elements);
    cy.layout({
      name: "cose-bilkent",
      animate: true,
      animationDuration: 500,
      randomize: true,
      nodeRepulsion: 4500,
      idealEdgeLength: 80,
      edgeElasticity: 0.45,
      gravity: 0.15,
      tile: true,
      padding: 30,
    } as unknown as cytoscape.LayoutOptions).run();
  }, [graph]);

  // 高亮
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.nodes().removeClass("highlighted");
    if (highlightedNodeIds && highlightedNodeIds.length > 0) {
      for (const id of highlightedNodeIds) {
        cy.getElementById(id).addClass("highlighted");
      }
    }
  }, [highlightedNodeIds]);

  return (
    <div
      ref={containerRef}
      className={cn("graph-grid w-full rounded-lg border border-outline-variant/30 bg-surface-container-lowest", className)}
      style={{ minHeight }}
    />
  );
}
