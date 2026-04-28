import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  EmptyState,
  IconSymbol,
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  Input,
  Label,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
  Spinner,
  CodeBlock,
  Progress,
  useToast,
} from "@/components/ui";
import { GraphCanvas } from "@/components/graph";
import {
  projects as projectsApi,
  ApiError,
  type GraphNode,
  type GraphEdge,
  type GraphResponse,
  type ExtractRequest,
  type LlmMode,
  type SseEvent,
} from "@/api";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";
import { cn } from "@/lib/utils";

/**
 * GraphTab — Phase 4c 完整版：
 *   - Cytoscape 画布（cose-bilkent 布局）
 *   - 抽取流式（POST /extract/stream）+ 实时预览节点/边追加
 *   - 节点点击：详情对话框 + person 类型提升为 Agent
 *
 * 业务不变量（notes 5.3 / 5.5）：
 *   - 抽取流式阶段使用预览 graph；done 后必须重新拉取真实 entities/graph/timeline
 *   - 预览节点 ID ≠ 数据库 ID，done 前不得作为真实 entity_id 使用
 *   - 节点提升只对 person 类型开放
 *   - cytoscape 渲染前需过滤 source/target 不存在的边（GraphCanvas 内已处理）
 */
export function GraphTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { projectId, project, graph, isLoadingGraph, refreshGraph, refreshTimeline } = ws;
  const { toast } = useToast();

  /* ===== 抽取状态 ===== */
  const [showExtractDialog, setShowExtractDialog] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [extractLogs, setExtractLogs] = useState<ExtractLogItem[]>([]);
  const [previewGraph, setPreviewGraph] = useState<GraphResponse | null>(null);
  const [extractProgress, setExtractProgress] = useState<{ processed?: number; total?: number }>({});
  const abortRef = useRef<(() => void) | null>(null);

  /* ===== 节点详情 / 提升 ===== */
  const [activeNode, setActiveNode] = useState<GraphNode | null>(null);

  /* ===== 派生：当前展示的 graph（抽取中 = preview，否则 = ws.graph） ===== */
  const displayGraph: GraphResponse = useMemo(() => {
    if (extracting && previewGraph) return previewGraph;
    return graph ?? { nodes: [], edges: [] };
  }, [extracting, previewGraph, graph]);

  const newPreviewIds = useMemo(
    () =>
      extracting && previewGraph
        ? previewGraph.nodes.slice(-5).map((n) => n.id) // 高亮最新 5 个预览节点
        : [],
    [extracting, previewGraph],
  );

  /* ===== Cleanup on unmount ===== */
  useEffect(() => {
    return () => {
      if (abortRef.current) abortRef.current();
    };
  }, []);

  /* ===== 启动抽取流 ===== */
  function startExtract(payload: ExtractRequest) {
    setShowExtractDialog(false);
    setExtracting(true);
    setExtractLogs([{ ts: Date.now(), tag: "SYS", text: "开始流式抽取…" }]);
    setPreviewGraph({ nodes: [], edges: [] });
    setExtractProgress({});

    // 抽取前清空 timeline 缓存（notes 5.3）
    refreshTimeline();

    abortRef.current = projectsApi.extractStream(projectId, payload, {
      onEvent: (e: SseEvent) => handleExtractEvent(e),
      onError: (err) => {
        setExtractLogs((prev) => [
          ...prev,
          { ts: Date.now(), tag: "ERR", text: err instanceof ApiError ? err.message : String(err) },
        ]);
        setExtracting(false);
        toast({
          title: "抽取失败",
          description: err instanceof ApiError ? err.message : String(err),
          variant: "error",
        });
      },
      onEnd: () => {
        // 短暂保留 preview 让用户看到最终预览，然后切回真实数据
        setTimeout(() => {
          setExtracting(false);
          setPreviewGraph(null);
          // done 后必须重新拉真实数据（notes 5.3 关键不变量）
          refreshGraph();
          refreshTimeline();
        }, 800);
      },
    });
  }

  function handleExtractEvent(e: SseEvent) {
    const data = e.data as Record<string, unknown>;
    switch (e.event) {
      case "node_added": {
        const n = data as unknown as GraphNode;
        setPreviewGraph((prev) => {
          if (!prev) return prev;
          if (prev.nodes.find((x) => x.id === n.id)) return prev;
          return { ...prev, nodes: [...prev.nodes, n] };
        });
        setExtractLogs((prev) => [
          ...prev.slice(-200),
          { ts: Date.now(), tag: "NODE", text: `${n.type ?? "?"} · ${n.label}` },
        ]);
        break;
      }
      case "edge_added": {
        const ed = data as unknown as GraphEdge;
        setPreviewGraph((prev) => {
          if (!prev) return prev;
          if (prev.edges.find((x) => x.id === ed.id)) return prev;
          return { ...prev, edges: [...prev.edges, ed] };
        });
        setExtractLogs((prev) => [
          ...prev.slice(-200),
          { ts: Date.now(), tag: "EDGE", text: `${ed.label ?? ed.type ?? "→"}: ${ed.source.slice(0, 6)} → ${ed.target.slice(0, 6)}` },
        ]);
        break;
      }
      case "batch_complete": {
        const processed = typeof data?.processed === "number" ? data.processed : undefined;
        const total = typeof data?.total === "number" ? data.total : undefined;
        const message = typeof data?.message === "string" ? data.message : "批次完成";
        setExtractProgress({ processed, total });
        setExtractLogs((prev) => [
          ...prev.slice(-200),
          {
            ts: Date.now(),
            tag: "BATCH",
            text: total ? `${processed}/${total} · ${message}` : message,
          },
        ]);
        break;
      }
      case "done": {
        setExtractLogs((prev) => [
          ...prev,
          {
            ts: Date.now(),
            tag: "DONE",
            text: `抽取完成 — entities=${(data.entity_count as number) ?? 0} relationships=${(data.relationship_count as number) ?? 0} timeline=${(data.timeline_count as number) ?? 0}`,
          },
        ]);
        toast({ title: "抽取完成", variant: "success" });
        break;
      }
      case "error": {
        const detail = (data?.detail as string) ?? "抽取错误";
        setExtractLogs((prev) => [...prev, { ts: Date.now(), tag: "ERR", text: detail }]);
        toast({ title: "抽取错误", description: detail, variant: "error" });
        setExtracting(false);
        break;
      }
      case "end":
        // SSE 终止信号，由 onEnd 处理 cleanup
        break;
      default:
        setExtractLogs((prev) => [
          ...prev.slice(-200),
          { ts: Date.now(), tag: e.event.toUpperCase(), text: JSON.stringify(data).slice(0, 80) },
        ]);
    }
  }

  function abortExtract() {
    if (abortRef.current) {
      abortRef.current();
      abortRef.current = null;
    }
    setExtracting(false);
    setPreviewGraph(null);
  }

  const hasGraph = (displayGraph.nodes.length ?? 0) > 0;

  return (
    <div className={cn("grid gap-margin", extracting ? "grid-cols-1 lg:grid-cols-[1fr_320px]" : "grid-cols-1")}>
      {/* 左：图谱主区 */}
      <Card className="min-h-[600px]">
        <CardHeader>
          <CardTitle>
            <IconSymbol name="hub" size={20} className="text-primary" />
            图谱 · {displayGraph.nodes.length} 节点 / {displayGraph.edges.length} 边
            {extracting && (
              <Badge variant="primary" className="ml-2 animate-pulse">
                抽取中…
              </Badge>
            )}
          </CardTitle>
          <div className="flex items-center gap-stack-sm">
            {extracting ? (
              <Button variant="destructive" size="sm" onClick={abortExtract}>
                <IconSymbol name="stop" size={14} />
                中止抽取
              </Button>
            ) : (
              <Button variant="secondary" size="sm" onClick={() => setShowExtractDialog(true)}>
                <IconSymbol name="auto_awesome" size={14} />
                {hasGraph ? "重新抽取" : "开始抽取"}
              </Button>
            )}
            <Button variant="ghost" size="sm" onClick={() => refreshGraph()} disabled={extracting}>
              <IconSymbol name="refresh" size={14} />
              刷新
            </Button>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          {isLoadingGraph && !extracting ? (
            <div className="p-margin">
              <Spinner label="加载图谱…" />
            </div>
          ) : !hasGraph && !extracting ? (
            <div className="p-margin">
              <EmptyState
                icon="hub"
                title="图谱为空"
                description={
                  (project?.document_count ?? 0) === 0
                    ? "请先到 Overview 上传材料，再回到此处启动 LLM 抽取。"
                    : "已上传材料，点击「开始抽取」执行 LLM 流式抽取实体、关系和时间线。"
                }
                action={
                  (project?.document_count ?? 0) > 0 && (
                    <Button onClick={() => setShowExtractDialog(true)}>
                      <IconSymbol name="auto_awesome" size={16} />
                      开始抽取
                    </Button>
                  )
                }
              />
            </div>
          ) : (
            <GraphCanvas
              graph={displayGraph}
              onNodeClick={(n) => setActiveNode(n)}
              highlightedNodeIds={newPreviewIds}
              minHeight={560}
            />
          )}
        </CardContent>
      </Card>

      {/* 右：抽取流式日志（仅抽取中显示） */}
      {extracting && (
        <Card className="min-h-[600px] flex flex-col">
          <CardHeader>
            <CardTitle>
              <IconSymbol name="terminal" size={18} className="text-tertiary" />
              抽取流
            </CardTitle>
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-secondary-fixed animate-pulse" />
              <span className="font-label-caps text-[11px] text-secondary-fixed">LIVE</span>
            </div>
          </CardHeader>
          <CardContent className="flex-1 flex flex-col gap-stack-sm p-stack-sm">
            {extractProgress.total ? (
              <Progress
                value={Math.min(
                  100,
                  ((extractProgress.processed ?? 0) / extractProgress.total) * 100,
                )}
              />
            ) : null}
            <CodeBlock className="flex-1 max-h-[480px] overflow-y-auto">
              {extractLogs
                .map((l) => `[${formatTime(l.ts)}] [${l.tag.padEnd(5)}] ${l.text}`)
                .join("\n")}
            </CodeBlock>
          </CardContent>
        </Card>
      )}

      <ExtractConfigDialog
        open={showExtractDialog}
        onOpenChange={setShowExtractDialog}
        onSubmit={startExtract}
      />
      <NodeDetailDialog
        node={activeNode}
        projectId={projectId}
        onClose={() => setActiveNode(null)}
        onPromoted={() => {
          setActiveNode(null);
          ws.refreshAgents();
          ws.refreshGraph();
          toast({ title: "已提升为 Agent", variant: "success" });
        }}
      />
    </div>
  );
}

/* ============ ExtractConfigDialog ============ */

function ExtractConfigDialog({
  open,
  onOpenChange,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onSubmit: (payload: ExtractRequest) => void;
}) {
  const [mode, setMode] = useState<LlmMode>("balanced");
  const [maxEntities, setMaxEntities] = useState(40);
  const [maxRelationships, setMaxRelationships] = useState(40);
  const [maxTimeline, setMaxTimeline] = useState(40);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="auto_awesome" size={18} className="mr-1.5 align-middle" />
            配置 LLM 抽取
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-stack-md">
          <p className="font-body-sm text-body-sm text-on-surface-variant">
            将基于已上传文档执行流式抽取，
            <strong className="text-tertiary">已有图谱、时间线会被覆盖</strong>。
          </p>
          <div className="space-y-1">
            <Label>LLM 模式</Label>
            <Select value={mode} onValueChange={(v) => setMode(v as LlmMode)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="fast">fast — 快速</SelectItem>
                <SelectItem value="balanced">balanced — 均衡</SelectItem>
                <SelectItem value="deep">deep — 深度</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="grid grid-cols-3 gap-stack-md">
            <div className="space-y-1">
              <Label>实体上限</Label>
              <Input
                type="number"
                min={5}
                max={500}
                value={maxEntities}
                onChange={(e) => setMaxEntities(Math.max(1, Number(e.target.value) || 1))}
              />
            </div>
            <div className="space-y-1">
              <Label>关系上限</Label>
              <Input
                type="number"
                min={5}
                max={500}
                value={maxRelationships}
                onChange={(e) => setMaxRelationships(Math.max(1, Number(e.target.value) || 1))}
              />
            </div>
            <div className="space-y-1">
              <Label>时间线上限</Label>
              <Input
                type="number"
                min={5}
                max={500}
                value={maxTimeline}
                onChange={(e) => setMaxTimeline(Math.max(1, Number(e.target.value) || 1))}
              />
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button
            onClick={() =>
              onSubmit({
                mode,
                max_entities: maxEntities,
                max_relationships: maxRelationships,
                max_timeline_events: maxTimeline,
              })
            }
          >
            <IconSymbol name="play_arrow" size={14} />
            开始抽取
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ NodeDetailDialog（含提升 Agent） ============ */

function NodeDetailDialog({
  node,
  projectId,
  onClose,
  onPromoted,
}: {
  node: GraphNode | null;
  projectId: string;
  onClose: () => void;
  onPromoted: () => void;
}) {
  const { toast } = useToast();
  const [roleType, setRoleType] = useState("");
  const open = !!node;
  const isPerson = node?.type === "person";

  const promoteMutation = useMutation({
    mutationFn: () => {
      if (!node) throw new Error("no node");
      return projectsApi.promoteGraphNodeToAgent(projectId, node.id, {
        entity_id: node.id,
        role_type: roleType.trim(),
      });
    },
    onSuccess: () => {
      setRoleType("");
      onPromoted();
    },
    onError: (err) =>
      toast({
        title: "提升失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  const handleClose = () => {
    setRoleType("");
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={(o) => !o && handleClose()}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="data_object" size={18} className="mr-1.5 align-middle" />
            {node?.label}
          </DialogTitle>
        </DialogHeader>
        {node && (
          <div className="space-y-stack-md">
            <div className="flex items-center gap-2 flex-wrap">
              {node.type && <Badge variant="primary">{node.type}</Badge>}
              <Badge variant="outline" className="font-data-mono text-[10px]">
                {node.id.slice(0, 8)}…
              </Badge>
            </div>
            {node.properties && Object.keys(node.properties).length > 0 && (
              <CodeBlock language="json" className="max-h-60">
                {JSON.stringify(node.properties, null, 2)}
              </CodeBlock>
            )}

            {isPerson ? (
              <div className="space-y-1 pt-2 border-t border-outline-variant/30">
                <Label>提升为 Agent — Role Type</Label>
                <Input
                  value={roleType}
                  onChange={(e) => setRoleType(e.target.value)}
                  placeholder="如：嫌疑人 / 证人 / 调查员"
                />
              </div>
            ) : (
              <p className="font-body-sm text-[11px] text-outline pt-2 border-t border-outline-variant/30">
                <IconSymbol name="info" size={12} className="align-middle mr-1" />
                仅 person 类型节点可提升为 Agent。
              </p>
            )}
          </div>
        )}
        <DialogFooter>
          <Button variant="ghost" onClick={handleClose}>
            关闭
          </Button>
          {isPerson && (
            <Button
              onClick={() => promoteMutation.mutate()}
              disabled={!roleType.trim() || promoteMutation.isPending}
            >
              {promoteMutation.isPending ? <Spinner /> : "提升为 Agent"}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ helpers ============ */

interface ExtractLogItem {
  ts: number;
  tag: string;
  text: string;
}

function formatTime(ts: number): string {
  const d = new Date(ts);
  return d.toTimeString().slice(0, 8);
}
