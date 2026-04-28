import { useMemo, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  EmptyState,
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  Input,
  Label,
  Spinner,
  IconSymbol,
  JsonEditor,
  type JsonEditorHandle,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
  useToast,
} from "@/components/ui";
import { agents as agentsApi, ApiError, type AgentItem, type LlmMode } from "@/api";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

/**
 * Agents Tab — Phase 4b：列表卡片 + Init 一键 + 编辑（PATCH JSON 字段）+ 删除。
 *
 * 注意：Init 依赖已抽取的 entities/relationships/timeline，
 *       后端会清空旧 agents 重建（参见 notes 8.4）。
 */
export function AgentsTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { projectId, agents, isLoadingAgents, project, refreshAgents } = ws;
  const { toast } = useToast();
  const [showInit, setShowInit] = useState(false);
  const [editTarget, setEditTarget] = useState<AgentItem | null>(null);

  const initMutation = useMutation({
    mutationFn: ({ mode, max_agents }: { mode?: LlmMode; max_agents?: number }) =>
      agentsApi.initAgents(projectId, { mode, max_agents }),
    onSuccess: (resp) => {
      toast({
        title: "Agent 已初始化",
        description: `生成 ${resp.total} 个角色`,
        variant: "success",
      });
      setShowInit(false);
      refreshAgents();
    },
    onError: (err) =>
      toast({
        title: "初始化失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  const deleteMutation = useMutation({
    mutationFn: (agentId: string) => agentsApi.deleteAgent(projectId, agentId),
    onSuccess: () => {
      toast({ title: "已删除", variant: "success" });
      refreshAgents();
    },
    onError: (err) =>
      toast({
        title: "删除失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  if (isLoadingAgents) {
    return (
      <Card>
        <CardContent>
          <Spinner label="加载 Agent…" />
        </CardContent>
      </Card>
    );
  }

  if (!agents.length) {
    return (
      <>
        <Card>
          <CardContent>
            <EmptyState
              icon="smart_toy"
              title="尚未生成 Agent"
              description={
                project && (project.entity_count ?? 0) === 0
                  ? "请先到 Overview 上传材料并执行 LLM 抽取，生成实体后再来初始化 Agent。"
                  : "点击下方按钮基于已抽取的 entities/relationships/timeline 一键生成 Agent 角色集。"
              }
              action={
                <Button onClick={() => setShowInit(true)} disabled={project?.entity_count === 0}>
                  <IconSymbol name="auto_awesome" size={16} />
                  初始化 Agent
                </Button>
              }
            />
          </CardContent>
        </Card>
        <AgentInitDialog
          open={showInit}
          onOpenChange={setShowInit}
          onSubmit={(opts) => initMutation.mutate(opts)}
          loading={initMutation.isPending}
        />
      </>
    );
  }

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle>
            <IconSymbol name="smart_toy" size={20} className="text-primary" />
            Agents · {agents.length}
          </CardTitle>
          <div className="flex items-center gap-stack-sm">
            <Button variant="secondary" size="sm" onClick={() => setShowInit(true)}>
              <IconSymbol name="auto_awesome" size={14} />
              重新初始化
            </Button>
            <Button variant="ghost" size="sm" onClick={() => refreshAgents()}>
              <IconSymbol name="refresh" size={14} />
              刷新
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter">
            {agents.map((a) => (
              <AgentCard
                key={a.id}
                agent={a}
                onEdit={() => setEditTarget(a)}
                onDelete={() => {
                  if (window.confirm(`删除 Agent ${a.role_type}？`)) {
                    deleteMutation.mutate(a.id);
                  }
                }}
                deleting={deleteMutation.isPending}
              />
            ))}
          </div>
        </CardContent>
      </Card>

      <AgentInitDialog
        open={showInit}
        onOpenChange={setShowInit}
        onSubmit={(opts) => initMutation.mutate(opts)}
        loading={initMutation.isPending}
      />
      <AgentEditDialog
        agent={editTarget}
        projectId={projectId}
        onClose={() => setEditTarget(null)}
        onSaved={() => {
          setEditTarget(null);
          refreshAgents();
        }}
      />
    </>
  );
}

/* ============ AgentCard ============ */

function AgentCard({
  agent,
  onEdit,
  onDelete,
  deleting,
}: {
  agent: AgentItem;
  onEdit: () => void;
  onDelete: () => void;
  deleting: boolean;
}) {
  const goalCount = useMemo(() => {
    const g = agent.goals_json;
    if (Array.isArray(g)) return g.length;
    if (g && typeof g === "object") return Object.keys(g).length;
    return 0;
  }, [agent.goals_json]);

  return (
    <Card>
      <CardContent className="p-stack-md space-y-stack-sm">
        <div className="flex items-center justify-between gap-2">
          <Badge variant="primary">{agent.role_type}</Badge>
          <Badge variant={agent.status === "active" ? "success" : "outline"}>{agent.status}</Badge>
        </div>
        <div className="font-data-mono text-[11px] text-outline truncate">{agent.id}</div>
        {agent.entity_id && (
          <div className="font-body-sm text-[12px] text-on-surface-variant truncate">
            <span className="text-outline">实体 </span>
            <span className="font-data-mono">{agent.entity_id}</span>
          </div>
        )}
        <div className="flex items-center gap-3 font-data-mono text-[11px] text-outline">
          <span>{goalCount} 个 Goal</span>
          <span>·</span>
          <span>{agent.persona_json ? "含 persona" : "无 persona"}</span>
        </div>
        <div className="flex items-center justify-end gap-1 pt-1">
          <Button size="sm" variant="ghost" onClick={onEdit} title="编辑">
            <IconSymbol name="edit" size={14} />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="text-error hover:bg-error-container/30"
            onClick={onDelete}
            disabled={deleting}
            title="删除"
          >
            <IconSymbol name="delete" size={14} />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

/* ============ AgentInitDialog ============ */

function AgentInitDialog({
  open,
  onOpenChange,
  onSubmit,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (opts: { mode?: LlmMode; max_agents?: number }) => void;
  loading: boolean;
}) {
  const [mode, setMode] = useState<LlmMode>("balanced");
  const [maxAgents, setMaxAgents] = useState<number>(8);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="auto_awesome" size={18} className="mr-1.5 align-middle" />
            初始化 Agent
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-stack-md">
          <p className="font-body-sm text-body-sm text-on-surface-variant">
            后端会基于已抽取的 entities/relationships/timeline 调用 LLM 生成角色集，
            并 <strong className="text-tertiary">清空旧 agents</strong>。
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
          <div className="space-y-1">
            <Label>Agent 数量上限</Label>
            <Input
              type="number"
              min={1}
              max={32}
              value={maxAgents}
              onChange={(e) => setMaxAgents(Math.max(1, Math.min(32, Number(e.target.value) || 1)))}
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button onClick={() => onSubmit({ mode, max_agents: maxAgents })} disabled={loading}>
            {loading ? <Spinner /> : "开始初始化"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ AgentEditDialog ============ */

const JSON_FIELDS = [
  { key: "goals_json", label: "Goals" },
  { key: "beliefs_json", label: "Beliefs" },
  { key: "traits_json", label: "Traits" },
  { key: "knowledge_scope_json", label: "Knowledge Scope" },
  { key: "relations_json", label: "Relations" },
  { key: "action_space_json", label: "Action Space" },
  { key: "persona_json", label: "Persona" },
] as const;

function AgentEditDialog({
  agent,
  projectId,
  onClose,
  onSaved,
}: {
  agent: AgentItem | null;
  projectId: string;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { toast } = useToast();
  const [roleType, setRoleType] = useState("");
  const [status, setStatus] = useState("");
  const [jsonTexts, setJsonTexts] = useState<Record<string, string>>({});
  const handles = useRef<Record<string, JsonEditorHandle | null>>({});

  // 当 agent 变化时初始化表单
  const open = !!agent;
  if (agent && roleType === "" && jsonTexts.goals_json === undefined) {
    setRoleType(agent.role_type);
    setStatus(agent.status);
    const next: Record<string, string> = {};
    for (const f of JSON_FIELDS) {
      const val = agent[f.key];
      next[f.key] = val ? JSON.stringify(val, null, 2) : "";
    }
    setJsonTexts(next);
  }

  const updateMutation = useMutation({
    mutationFn: () => {
      if (!agent) throw new Error("no agent");
      const payload: Record<string, unknown> = {
        role_type: roleType,
        status,
      };
      for (const f of JSON_FIELDS) {
        const handle = handles.current[f.key];
        if (handle) {
          try {
            const parsed = handle.parse();
            if (parsed !== undefined) payload[f.key] = parsed;
          } catch (err) {
            throw new Error(`${f.label}: ${(err as Error).message}`);
          }
        }
      }
      return agentsApi.updateAgent(projectId, agent.id, payload);
    },
    onSuccess: () => {
      toast({ title: "已保存", variant: "success" });
      // 重置本地表单
      setRoleType("");
      setStatus("");
      setJsonTexts({});
      onSaved();
    },
    onError: (err) =>
      toast({
        title: "保存失败",
        description: err instanceof ApiError ? err.message : (err as Error).message,
        variant: "error",
      }),
  });

  const handleClose = () => {
    setRoleType("");
    setStatus("");
    setJsonTexts({});
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={(o) => !o && handleClose()}>
      <DialogContent className="max-w-3xl max-h-[80vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="edit" size={18} className="mr-1.5 align-middle" />
            编辑 Agent
          </DialogTitle>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-stack-md">
          <div className="space-y-1">
            <Label>Role Type</Label>
            <Input value={roleType} onChange={(e) => setRoleType(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>Status</Label>
            <Input value={status} onChange={(e) => setStatus(e.target.value)} />
          </div>
        </div>
        <div className="space-y-stack-md">
          {JSON_FIELDS.map((f) => (
            <div key={f.key} className="space-y-1">
              <Label>{f.label}（JSON）</Label>
              <JsonEditor
                ref={(h) => {
                  handles.current[f.key] = h;
                }}
                value={jsonTexts[f.key] ?? ""}
                onChange={(text) => setJsonTexts((prev) => ({ ...prev, [f.key]: text }))}
                rows={4}
              />
            </div>
          ))}
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={handleClose}>
            取消
          </Button>
          <Button onClick={() => updateMutation.mutate()} disabled={updateMutation.isPending}>
            {updateMutation.isPending ? <Spinner /> : "保存"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
