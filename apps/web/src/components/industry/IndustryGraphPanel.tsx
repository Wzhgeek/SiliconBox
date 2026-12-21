import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  Eye,
  EyeOff,
  Loader2,
  Network,
  RefreshCw,
} from "lucide-react";
import { toast } from "sonner";

import GraphView, { type TappedNode } from "@/components/GraphView";
import { Button } from "@/components/ui/button";
import { api, type GraphData, type GraphNode } from "@/lib/api";
import {
  describeDetail,
  industryApi,
  IndustryApiError,
  type IndustryGraphSeedResult,
} from "@/lib/industry-api";
import { queryKeys } from "@/lib/query-client";
import { cn } from "@/lib/utils";

const TEMPLATE_CODE = "HB-01";
const EVIDENCE_FALLBACK: Record<string, { label: string; source: string }> = {
  E01: { label: "订单优先级", source: "订单.csv · 行 2–3" },
  E02: { label: "账面与冻结", source: "台账.csv · 行 2" },
  E03: { label: "成品、来料与产能", source: "产能.md · p1" },
  E04: { label: "报价与互斥", source: "报价.csv · 行 2–3" },
  E05: { label: "车次减半", source: "演练脚本.md · p2" },
};

const HIDDEN_ATTR_KEYS = new Set([
  "summary",
  "evidence_codes",
  "source_kind",
  "template_code",
  "seed_source",
  "excerpt",
]);

const EMPTY_GRAPH: GraphData = {
  nodes: [],
  edges: [],
  stats: { node_count: 0, edge_count: 0 },
  metadata: {},
};

function evidenceCodes(attrs: Record<string, unknown> | undefined): string[] {
  const raw = attrs?.evidence_codes;
  const list = Array.isArray(raw)
    ? raw
    : typeof raw === "string"
      ? raw.split(/[,\s]+/)
      : [];
  return list
    .map((value) => String(value).trim().toUpperCase())
    .filter((value) => /^E\d{2}$/.test(value));
}

function valueText(value: unknown): string {
  if (value == null) return "—";
  if (typeof value === "boolean") return value ? "是" : "否";
  if (Array.isArray(value)) return value.map(valueText).join("、");
  if (typeof value === "object") {
    try {
      return JSON.stringify(value);
    } catch {
      return String(value);
    }
  }
  return String(value);
}

function graphWithStats(
  graph: GraphData,
  nodes: GraphNode[],
): GraphData {
  const ids = new Set(nodes.map((node) => node.id));
  const edges = graph.edges.filter(
    (edge) => ids.has(edge.source) && ids.has(edge.target),
  );
  return {
    ...graph,
    nodes,
    edges,
    stats: {
      ...graph.stats,
      node_count: nodes.length,
      edge_count: edges.length,
      nodes: nodes.length,
      edges: edges.length,
    },
  };
}

function errorMessage(error: unknown): string {
  if (error instanceof IndustryApiError) return error.message;
  if (error instanceof Error) return error.message;
  return describeDetail(error);
}

function isHB01Node(node: GraphNode): boolean {
  return (
    node.attrs?.seed_source === "hb01-demo" ||
    node.attrs?.template_code === TEMPLATE_CODE
  );
}

export default function IndustryGraphPanel({
  projectId,
  canSeed,
}: {
  projectId: string;
  canSeed: boolean;
}) {
  const queryClient = useQueryClient();
  const graphKey = ["industry", projectId, "hb01-graph"] as const;
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showEvidence, setShowEvidence] = useState(true);

  const graphQuery = useQuery({
    queryKey: graphKey,
    queryFn: () => api.getGraph(projectId),
    enabled: Boolean(projectId),
  });

  const seedMutation = useMutation({
    mutationFn: () => industryApi.seedGraph(projectId),
    onSuccess: (result: IndustryGraphSeedResult) => {
      queryClient.setQueryData(graphKey, result.graph);
      void queryClient.invalidateQueries({
        queryKey: queryKeys.graph.all(projectId),
      });
      if (!selectedId) {
        const firstEvent =
          result.graph.nodes.find((node) => node.type === "event") ??
          result.graph.nodes[0];
        if (firstEvent) setSelectedId(firstEvent.id);
      }
      toast.success(
        `决策图谱已写入项目：${result.graph.nodes.length} 个实体、${result.graph.edges.length} 条关系、${result.document_count} 份来源材料。`,
      );
    },
    onError: (error) => {
      toast.error(`图谱生成失败：${errorMessage(error)}`);
    },
  });

  const rawGraph = graphQuery.data ?? EMPTY_GRAPH;
  const hasHB01 = useMemo(
    () => rawGraph.nodes.some(isHB01Node),
    [rawGraph.nodes],
  );
  const hb01Graph = useMemo(() => {
    if (!hasHB01) return rawGraph;
    return graphWithStats(
      rawGraph,
      rawGraph.nodes.filter(isHB01Node),
    );
  }, [hasHB01, rawGraph]);

  const visibleGraph = useMemo(() => {
    if (showEvidence || !hasHB01) return hb01Graph;
    return graphWithStats(
      hb01Graph,
      hb01Graph.nodes.filter((node) => node.type !== "evidence"),
    );
  }, [hasHB01, hb01Graph, showEvidence]);

  const coverage = useMemo(() => {
    const docs = new Map<string, { label: string; source: string }>();
    for (const [code, fallback] of Object.entries(EVIDENCE_FALLBACK)) {
      docs.set(code, fallback);
    }
    for (const node of hb01Graph.nodes) {
      if (node.type !== "evidence") continue;
      const code = String(
        node.attrs?.evidence_code ?? node.attrs?.code ?? "",
      ).toUpperCase();
      if (!code) continue;
      docs.set(code, {
        label: String(
          node.attrs?.label ?? node.label.replace(`E${code.slice(1)} · `, ""),
        ),
        source: String(node.attrs?.source ?? docs.get(code)?.source ?? ""),
      });
    }
    const counts = new Map<string, number>();
    const mention = (node: GraphNode) => {
      for (const code of evidenceCodes(node.attrs)) {
        counts.set(code, (counts.get(code) ?? 0) + 1);
      }
    };
    hb01Graph.nodes.forEach(mention);
    return [...docs.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([code, meta]) => ({
        code,
        ...meta,
        count: counts.get(code) ?? 0,
      }));
  }, [hb01Graph.nodes]);

  const selectedNode = useMemo(
    () =>
      visibleGraph.nodes.find((node) => node.id === selectedId) ?? null,
    [selectedId, visibleGraph.nodes],
  );

  const selectedRelations = useMemo(() => {
    if (!selectedNode) return [];
    const nodesById = new Map(
      visibleGraph.nodes.map((node) => [node.id, node]),
    );
    return visibleGraph.edges
      .filter(
        (edge) =>
          edge.source === selectedNode.id ||
          edge.target === selectedNode.id,
      )
      .map((edge) => {
        const incoming = edge.target === selectedNode.id;
        const otherId = incoming ? edge.source : edge.target;
        return {
          id: edge.id,
          direction: incoming ? "in" : "out",
          type: edge.type,
          other: nodesById.get(otherId),
        };
      })
      .filter((item) => Boolean(item.other));
  }, [selectedNode, visibleGraph.edges, visibleGraph.nodes]);

  const selectNode = (node: TappedNode) => {
    setSelectedId(node.id);
  };

  const hasGraph = hb01Graph.nodes.length > 0;
  const evidenceNodes = hb01Graph.nodes.filter(
    (node) => node.type === "evidence",
  ).length;
  const attrEntries = selectedNode
    ? Object.entries(selectedNode.attrs ?? {}).filter(
        ([key]) => !HIDDEN_ATTR_KEYS.has(key),
      )
    : [];
  const selectedCodes = selectedNode
    ? evidenceCodes(selectedNode.attrs)
    : [];

  return (
    <section
      id="industry-graph"
      aria-labelledby="industry-graph-title"
      className="rounded-xl border border-border bg-card p-4 shadow-sm sm:p-5"
    >
      <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
        <div className="min-w-0">
          <p className="flex items-center gap-2 font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-primary">
            <Network className="h-3.5 w-3.5" aria-hidden="true" />
            Evidence graph · 决策图谱
          </p>
          <h2
            id="industry-graph-title"
            className="mt-2 text-[24px] font-semibold tracking-[-0.02em] text-foreground sm:text-[28px]"
          >
            从证据到交付的影响链
          </h2>
          <p className="mt-1.5 max-w-3xl text-[13px] leading-relaxed text-muted-foreground">
            把订单、库存、方案与约束放进同一张关系图。点选节点回看事实与来源，沿连线追踪每一项决策的依据。
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {hasGraph ? (
            <>
              <span className="inline-flex items-center gap-1.5 rounded-md border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-1.5 text-[11.5px] font-medium text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                已写入项目 · {hb01Graph.nodes.length} 实体 / {hb01Graph.edges.length} 关系
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setShowEvidence((value) => !value)}
                className="h-8 gap-1.5 rounded-md px-3 text-[12px]"
              >
                {showEvidence ? (
                  <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {showEvidence ? "仅看业务节点" : "显示证据节点"}
              </Button>
            </>
          ) : null}
          <Button
            type="button"
            onClick={() => seedMutation.mutate()}
            disabled={!canSeed || seedMutation.isPending}
            className="h-9 gap-1.5 rounded-md px-4 text-[12.5px]"
          >
            {seedMutation.isPending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : hasGraph ? (
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <Network className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {seedMutation.isPending
              ? "正在生成决策图谱…"
              : hasGraph
                ? "同步图谱数据"
                : "生成决策图谱"}
          </Button>
        </div>
      </div>

      {!canSeed && !hasGraph ? (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-border bg-muted/40 px-3.5 py-2.5 text-[12.5px] text-muted-foreground">
          <Database className="h-4 w-4 shrink-0" aria-hidden="true" />
          先在第一步创建 HB-01 场景草稿，再生成这套决策图谱。
        </div>
      ) : null}

      {graphQuery.isError ? (
        <div className="mt-4 flex flex-col gap-2 rounded-lg border border-rose-500/30 bg-rose-500/[0.05] px-3.5 py-3 text-[12.5px] text-rose-700 dark:text-rose-300 sm:flex-row sm:items-center">
          <span className="flex min-w-0 flex-1 items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            图谱读取失败：{errorMessage(graphQuery.error)}
          </span>
          <button
            type="button"
            onClick={() => void graphQuery.refetch()}
            className="w-fit font-medium underline underline-offset-2"
          >
            重试
          </button>
        </div>
      ) : null}

      {!hasGraph && !graphQuery.isLoading ? (
        <div className="mt-4 grid gap-4 rounded-xl border border-dashed border-border bg-muted/30 p-5 md:grid-cols-[minmax(0,1fr)_minmax(280px,0.8fr)] md:items-center">
          <div className="min-w-0">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <Network className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-3 text-[16px] font-semibold">
              将五份材料连接成一张决策图谱
            </h3>
            <p className="mt-1.5 max-w-xl text-[13px] leading-relaxed text-muted-foreground">
              图谱会写入项目数据库，包含供应商延期、库存拆分、方案报价、互斥约束和逐条证据。生成后，节点与关系随项目一同保存。
            </p>
          </div>
          <ol className="space-y-2 text-[12.5px] text-muted-foreground">
            {[
              "5 份原始材料归档为项目文档",
              "事件、资源、订单、方案与约束落库",
              "每个节点关联 E01–E05 证据编号",
            ].map((line, index) => (
              <li key={line} className="flex items-start gap-2.5">
                <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary/10 font-mono text-[10px] font-semibold text-primary">
                  {index + 1}
                </span>
                <span className="leading-relaxed">{line}</span>
              </li>
            ))}
          </ol>
        </div>
      ) : null}

      {graphQuery.isLoading && !hasGraph ? (
        <div className="mt-4 flex h-[240px] items-center justify-center rounded-xl border border-border bg-muted/30">
          <span className="flex items-center gap-2 text-[13px] text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin text-primary" aria-hidden="true" />
            正在读取项目图谱…
          </span>
        </div>
      ) : null}

      {hasGraph ? (
        <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 overflow-hidden rounded-xl border border-border bg-[#eaf0f8] dark:bg-background">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-b border-border/80 px-3.5 py-2.5 text-[11.5px] text-muted-foreground">
              <span className="flex items-center gap-1.5 font-medium text-foreground">
                <Database className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                {hb01Graph.nodes.length} 个实体 · {hb01Graph.edges.length} 条关系
              </span>
              <span>{evidenceNodes} 条来源证据</span>
              <span className="text-muted-foreground/80">点选节点查看事实与关联</span>
            </div>
            <div className="h-[500px] min-h-[420px] w-full sm:h-[560px]">
              <GraphView
                graph={visibleGraph}
                compact
                hideEdgeLabels
                showHoverCard={false}
                onTapNode={selectNode}
                layoutKey={`hb01:${visibleGraph.nodes.length}:${visibleGraph.edges.length}:${showEvidence ? "all" : "core"}`}
              />
            </div>
          </div>

          <aside className="min-w-0 rounded-xl border border-border bg-background/60 p-4">
            {selectedNode ? (
              <>
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-primary">
                      节点详情
                    </p>
                    <h3 className="mt-1.5 text-[16px] font-semibold leading-snug">
                      {selectedNode.label}
                    </h3>
                  </div>
                  <span className="shrink-0 rounded-md bg-primary/10 px-2 py-1 font-mono text-[10px] text-primary">
                    {selectedNode.type}
                  </span>
                </div>
                {typeof selectedNode.attrs?.summary === "string" ? (
                  <p className="mt-3 text-[13px] leading-relaxed text-muted-foreground">
                    {selectedNode.attrs.summary}
                  </p>
                ) : null}
                {selectedCodes.length > 0 ? (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {selectedCodes.map((code) => (
                      <span
                        key={code}
                        className="rounded border border-primary/25 bg-primary/[0.06] px-1.5 py-0.5 font-mono text-[10px] font-medium text-primary"
                      >
                        {code}
                      </span>
                    ))}
                  </div>
                ) : null}
                {attrEntries.length > 0 ? (
                  <dl className="mt-4 grid grid-cols-[88px_minmax(0,1fr)] gap-x-2 gap-y-1.5 border-t border-border/75 pt-3 text-[12px] leading-relaxed">
                    {attrEntries.slice(0, 8).map(([key, value]) => (
                      <div key={key} className="contents">
                        <dt className="truncate text-muted-foreground" title={key}>
                          {key}
                        </dt>
                        <dd className="break-words text-foreground">
                          {valueText(value)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                ) : null}
                <div className="mt-4 border-t border-border/75 pt-3">
                  <h4 className="text-[12.5px] font-semibold">
                    关联关系 · {selectedRelations.length}
                  </h4>
                  {selectedRelations.length > 0 ? (
                    <div className="mt-2 max-h-[180px] space-y-1.5 overflow-y-auto pr-1">
                      {selectedRelations.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          onClick={() => setSelectedId(item.other?.id ?? null)}
                          className="flex w-full items-start gap-2 rounded-md border border-border/80 bg-card px-2.5 py-2 text-left text-[12px] leading-snug transition-colors hover:border-primary/50 hover:bg-primary/[0.04]"
                        >
                          <span className="mt-0.5 shrink-0 font-mono text-[10px] text-primary">
                            {item.direction === "in" ? "←" : "→"}
                          </span>
                          <span className="min-w-0">
                            <span className="block font-medium text-foreground">
                              {item.type}
                            </span>
                            <span className="mt-0.5 block truncate text-muted-foreground">
                              {item.other?.label}
                            </span>
                          </span>
                        </button>
                      ))}
                    </div>
                  ) : (
                    <p className="mt-2 text-[12px] text-muted-foreground">
                      该节点暂无关联关系。
                    </p>
                  )}
                </div>
              </>
            ) : (
              <div className="flex h-full min-h-[260px] flex-col justify-center">
                <Network className="h-6 w-6 text-primary" aria-hidden="true" />
                <h3 className="mt-3 text-[15px] font-semibold">选择任意节点</h3>
                <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted-foreground">
                  点击图谱中的节点，这里会展示它的事实字段、证据编号，以及所有流入和流出的关系。
                </p>
              </div>
            )}
          </aside>
        </div>
      ) : null}

      {hasGraph ? (
        <div className="mt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-[14px] font-semibold">证据覆盖 · 5 份原始材料</h3>
            <span className="text-[11.5px] text-muted-foreground">
              每个证据编号都可回到原文；图中节点按引用关联合并统计
            </span>
          </div>
          <div className="mt-2.5 grid gap-2.5 sm:grid-cols-2 xl:grid-cols-5">
            {coverage.map((item) => (
              <div
                key={item.code}
                className={cn(
                  "rounded-lg border border-border bg-background/55 p-3",
                  item.count === 0 && "border-dashed opacity-70",
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] font-semibold text-primary">
                    {item.code}
                  </span>
                  <span className="font-mono text-[10px] text-muted-foreground">
                    {item.count} 处引用
                  </span>
                </div>
                <p className="mt-1.5 text-[12.5px] font-medium text-foreground">
                  {item.label}
                </p>
                <p className="mt-0.5 text-[11px] leading-relaxed text-muted-foreground">
                  {item.source}
                </p>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
