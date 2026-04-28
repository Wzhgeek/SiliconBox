import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Button,
  Badge,
  Input,
  Label,
  Switch,
  EmptyState,
  Spinner,
  IconSymbol,
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
  CodeBlock,
  useToast,
} from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";
import {
  llm,
  ApiError,
  type LlmProvider,
  type LlmProviderCreateRequest,
  type LlmProviderUpdateRequest,
  type LlmModel,
  type LlmModelCreateRequest,
  type LlmModelUpdateRequest,
  type LlmRoutingPolicy,
  type LlmRoutingCandidate,
  type LlmRoutingPolicyCreateRequest,
  type RoutingActionType,
  type LlmTaskType,
  type LlmMode,
  type ID,
} from "@/api";
import { cn } from "@/lib/utils";

const TASK_TYPES: LlmTaskType[] = [
  "extract",
  "graph_judge",
  "agent_init",
  "dialogue",
  "simulation_decision",
  "simulation_plan",
  "simulation_reflection",
  "report_builder",
  "report_chat",
];

/**
 * LLMConfigPage（Phase 5b）— 18 个接口落地，分 3 个面板：
 *   1. Providers: CRUD + discover-models + sync-models
 *   2. Models: CRUD + connectivity-test + Provider 过滤
 *   3. Routing: Policies + Candidates 嵌套 + resolve 预览
 */
export default function LLMConfigPage() {
  const [tab, setTab] = useState<"providers" | "models" | "routing">("providers");
  return (
    <>
      <PlaceholderAppBar title="LLM Config" />
      <div className="p-margin space-y-margin">
        <header>
          <h1 className="font-h1 text-h1 text-on-surface tracking-tight">LLM 路由控制面</h1>
          <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
            Provider × Model × Routing Policy × Candidate + discover/sync/connectivity-test/resolve。
          </p>
        </header>
        <Tabs value={tab} onValueChange={(v) => setTab(v as typeof tab)}>
          <TabsList>
            <TabsTrigger value="providers">
              <IconSymbol name="cloud" size={14} className="mr-1" />
              Providers
            </TabsTrigger>
            <TabsTrigger value="models">
              <IconSymbol name="model_training" size={14} className="mr-1" />
              Models
            </TabsTrigger>
            <TabsTrigger value="routing">
              <IconSymbol name="alt_route" size={14} className="mr-1" />
              Routing
            </TabsTrigger>
          </TabsList>
          <TabsContent value="providers">
            <ProviderPanel />
          </TabsContent>
          <TabsContent value="models">
            <ModelPanel />
          </TabsContent>
          <TabsContent value="routing">
            <RoutingPanel />
          </TabsContent>
        </Tabs>
      </div>
    </>
  );
}

/* ============ ProviderPanel ============ */

function ProviderPanel() {
  const qc = useQueryClient();
  const { toast } = useToast();
  const [showCreate, setShowCreate] = useState(false);
  const [editTarget, setEditTarget] = useState<LlmProvider | null>(null);

  const query = useQuery({ queryKey: ["llm", "providers"], queryFn: () => llm.listProviders() });

  const deleteMutation = useMutation({
    mutationFn: (id: ID) => llm.deleteProvider(id),
    onSuccess: () => {
      toast({ title: "已删除 Provider", variant: "success" });
      qc.invalidateQueries({ queryKey: ["llm", "providers"] });
      qc.invalidateQueries({ queryKey: ["llm", "models"] });
    },
    onError: (e) => toastErr(toast, "删除失败", e),
  });

  const discoverMutation = useMutation({
    mutationFn: (id: ID) =>
      llm.discoverProviderModels(id, {
        import_all: true,
        overwrite_existing: false,
        mark_new_enabled: true,
      }),
    onSuccess: (resp) => {
      toast({
        title: "已发现并导入模型",
        description: `imported=${resp.imported} skipped=${resp.skipped} total_seen=${resp.total_seen}`,
        variant: "success",
      });
      qc.invalidateQueries({ queryKey: ["llm", "models"] });
    },
    onError: (e) => toastErr(toast, "discover-models 失败", e),
  });

  const syncMutation = useMutation({
    mutationFn: (id: ID) => llm.syncProviderModels(id),
    onSuccess: (resp) => {
      toast({ title: "已同步模型", description: `updated=${resp.updated}`, variant: "success" });
      qc.invalidateQueries({ queryKey: ["llm", "models"] });
    },
    onError: (e) => toastErr(toast, "sync-models 失败", e),
  });

  const items = query.data ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <IconSymbol name="cloud" size={20} className="text-primary" />
          Providers · {items.length}
        </CardTitle>
        <Button variant="primary" size="sm" onClick={() => setShowCreate(true)}>
          <IconSymbol name="add" size={14} />
          新增 Provider
        </Button>
      </CardHeader>
      <CardContent>
        {query.isLoading ? (
          <Spinner label="加载 Providers…" />
        ) : items.length === 0 ? (
          <EmptyState
            icon="cloud"
            title="尚未配置 Provider"
            description="新增首个 Provider 后即可在 Models 中发现/同步上游模型。"
            action={
              <Button onClick={() => setShowCreate(true)}>
                <IconSymbol name="add" size={16} />
                新增 Provider
              </Button>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-body-sm text-body-sm">
              <thead className="font-label-caps text-label-caps text-outline">
                <tr>
                  <th className="py-2 pr-3">Code</th>
                  <th className="py-2 pr-3">名称</th>
                  <th className="py-2 pr-3">Kind</th>
                  <th className="py-2 pr-3">Endpoint</th>
                  <th className="py-2 pr-3">健康</th>
                  <th className="py-2 pr-3">启用</th>
                  <th className="py-2 pr-3 text-right">操作</th>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => (
                  <tr
                    key={p.id}
                    className="border-t border-outline-variant/30 hover:bg-surface-container-high/40"
                  >
                    <td className="py-2 pr-3 font-data-mono text-tertiary">{p.code}</td>
                    <td className="py-2 pr-3 text-on-surface">{p.name}</td>
                    <td className="py-2 pr-3 font-data-mono text-[11px] text-on-surface-variant">
                      {p.provider_kind} / {p.transport_kind}
                    </td>
                    <td className="py-2 pr-3 font-data-mono text-[11px] text-outline truncate max-w-[260px]">
                      {p.base_url ?? "—"}
                    </td>
                    <td className="py-2 pr-3">
                      <Badge
                        variant={
                          p.health_status === "ok" || p.health_status === "healthy"
                            ? "success"
                            : p.health_status === "down" || p.health_status === "error"
                              ? "error"
                              : "outline"
                        }
                      >
                        {p.health_status ?? "unknown"}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3">
                      <Badge variant={p.enabled ? "success" : "outline"}>
                        {p.enabled ? "on" : "off"}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => discoverMutation.mutate(p.id)}
                          disabled={discoverMutation.isPending}
                          title="发现模型"
                        >
                          <IconSymbol name="search" size={14} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => syncMutation.mutate(p.id)}
                          disabled={syncMutation.isPending}
                          title="同步模型"
                        >
                          <IconSymbol name="sync" size={14} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => setEditTarget(p)}
                          title="编辑"
                        >
                          <IconSymbol name="edit" size={14} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-error hover:bg-error-container/30"
                          onClick={() => {
                            if (window.confirm(`删除 Provider「${p.name}」？关联模型与策略也将受影响。`)) {
                              deleteMutation.mutate(p.id);
                            }
                          }}
                          title="删除"
                        >
                          <IconSymbol name="delete" size={14} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
      <ProviderEditDialog
        open={showCreate}
        onOpenChange={setShowCreate}
        mode="create"
        onDone={() => {
          setShowCreate(false);
          qc.invalidateQueries({ queryKey: ["llm", "providers"] });
        }}
      />
      <ProviderEditDialog
        open={!!editTarget}
        onOpenChange={(o) => !o && setEditTarget(null)}
        mode="edit"
        provider={editTarget ?? undefined}
        onDone={() => {
          setEditTarget(null);
          qc.invalidateQueries({ queryKey: ["llm", "providers"] });
        }}
      />
    </Card>
  );
}

function ProviderEditDialog({
  open,
  onOpenChange,
  mode,
  provider,
  onDone,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  mode: "create" | "edit";
  provider?: LlmProvider;
  onDone: () => void;
}) {
  const { toast } = useToast();
  const [code, setCode] = useState(provider?.code ?? "");
  const [name, setName] = useState(provider?.name ?? "");
  const [providerKind, setProviderKind] = useState(provider?.provider_kind ?? "openai_compatible");
  const [transportKind, setTransportKind] = useState(provider?.transport_kind ?? "http");
  const [baseUrl, setBaseUrl] = useState(provider?.base_url ?? "");
  const [apiKey, setApiKey] = useState("");
  const [enabled, setEnabled] = useState(provider?.enabled ?? true);

  // 当 dialog 重开 / provider 变化时重置表单
  useMemo(() => {
    if (open) {
      setCode(provider?.code ?? "");
      setName(provider?.name ?? "");
      setProviderKind(provider?.provider_kind ?? "openai_compatible");
      setTransportKind(provider?.transport_kind ?? "http");
      setBaseUrl(provider?.base_url ?? "");
      setApiKey("");
      setEnabled(provider?.enabled ?? true);
    }
  }, [open, provider]);

  const mutation = useMutation({
    mutationFn: () => {
      if (mode === "create") {
        const payload: LlmProviderCreateRequest = {
          code: code.trim(),
          name: name.trim(),
          provider_kind: providerKind,
          transport_kind: transportKind,
          base_url: baseUrl.trim() || undefined,
          api_key: apiKey.trim() || undefined,
          enabled,
        };
        return llm.createProvider(payload);
      } else {
        if (!provider) throw new Error("no provider");
        const payload: LlmProviderUpdateRequest = {
          name: name.trim(),
          base_url: baseUrl.trim() || undefined,
          api_key: apiKey.trim() || undefined,
          enabled,
        };
        return llm.updateProvider(provider.id, payload);
      }
    },
    onSuccess: () => {
      toast({ title: mode === "create" ? "已创建" : "已保存", variant: "success" });
      onDone();
    },
    onError: (e) => toastErr(toast, "保存失败", e),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="cloud" size={18} className="mr-1.5 align-middle" />
            {mode === "create" ? "新增 Provider" : "编辑 Provider"}
          </DialogTitle>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-stack-md">
          <div className="space-y-1">
            <Label>code（唯一标识）</Label>
            <Input
              value={code}
              onChange={(e) => setCode(e.target.value)}
              disabled={mode === "edit"}
              placeholder="openai / doubao / volcengine …"
            />
          </div>
          <div className="space-y-1">
            <Label>name（显示名）</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>provider_kind</Label>
            <Input
              value={providerKind}
              onChange={(e) => setProviderKind(e.target.value)}
              disabled={mode === "edit"}
              placeholder="openai_compatible / ollama / volcengine …"
            />
          </div>
          <div className="space-y-1">
            <Label>transport_kind</Label>
            <Input
              value={transportKind}
              onChange={(e) => setTransportKind(e.target.value)}
              disabled={mode === "edit"}
              placeholder="http / sdk"
            />
          </div>
          <div className="col-span-2 space-y-1">
            <Label>base_url</Label>
            <Input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://api.openai.com/v1"
            />
          </div>
          <div className="col-span-2 space-y-1">
            <Label>api_key{mode === "edit" && "（留空保持原值）"}</Label>
            <Input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder={mode === "edit" ? "•••• 不修改请留空" : "sk-…"}
            />
          </div>
          <div className="col-span-2 flex items-center gap-2">
            <Switch checked={enabled} onCheckedChange={setEnabled} id="prov-enabled" />
            <Label htmlFor="prov-enabled" className="cursor-pointer">
              启用
            </Label>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button
            onClick={() => mutation.mutate()}
            disabled={
              !name.trim() || (mode === "create" && (!code.trim() || !providerKind.trim())) || mutation.isPending
            }
          >
            {mutation.isPending ? <Spinner /> : "保存"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ ModelPanel ============ */

function ModelPanel() {
  const qc = useQueryClient();
  const { toast } = useToast();
  const [filterProvider, setFilterProvider] = useState<string>("__all__");
  const [showCreate, setShowCreate] = useState(false);
  const [editTarget, setEditTarget] = useState<LlmModel | null>(null);

  const providersQuery = useQuery({
    queryKey: ["llm", "providers"],
    queryFn: () => llm.listProviders(),
  });
  const modelsQuery = useQuery({
    queryKey: ["llm", "models"],
    queryFn: () => llm.listModels(),
  });

  const providers = providersQuery.data ?? [];
  const providerMap = useMemo(
    () => new Map(providers.map((p) => [p.id, p])),
    [providers],
  );

  const models = useMemo(() => {
    const all = modelsQuery.data ?? [];
    if (filterProvider === "__all__") return all;
    return all.filter((m) => m.provider_id === filterProvider);
  }, [modelsQuery.data, filterProvider]);

  const deleteMutation = useMutation({
    mutationFn: (id: ID) => llm.deleteModel(id),
    onSuccess: () => {
      toast({ title: "已删除 Model", variant: "success" });
      qc.invalidateQueries({ queryKey: ["llm", "models"] });
    },
    onError: (e) => toastErr(toast, "删除失败", e),
  });

  const testMutation = useMutation({
    mutationFn: (id: ID) => llm.testModelConnectivity(id),
    onSuccess: (resp) => {
      toast({
        title: resp.ok ? "连通性 OK" : "连通性失败",
        description: `${resp.message ?? ""}${resp.latency_ms != null ? ` · ${resp.latency_ms}ms` : ""}`,
        variant: resp.ok ? "success" : "error",
      });
    },
    onError: (e) => toastErr(toast, "测试失败", e),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <IconSymbol name="model_training" size={20} className="text-primary" />
          Models · {models.length}
        </CardTitle>
        <div className="flex items-center gap-stack-sm">
          <Select value={filterProvider} onValueChange={setFilterProvider}>
            <SelectTrigger className="w-48">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__all__">全部 Provider</SelectItem>
              {providers.map((p) => (
                <SelectItem key={p.id} value={p.id}>
                  {p.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Button
            variant="primary"
            size="sm"
            onClick={() => setShowCreate(true)}
            disabled={providers.length === 0}
            title={providers.length === 0 ? "请先创建 Provider" : ""}
          >
            <IconSymbol name="add" size={14} />
            新增 Model
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {modelsQuery.isLoading ? (
          <Spinner label="加载 Models…" />
        ) : models.length === 0 ? (
          <EmptyState
            icon="model_training"
            title="尚无 Model"
            description="可在 Providers Tab 选中 Provider 后点击「发现模型」一键导入，或在此处手动创建。"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-body-sm text-body-sm">
              <thead className="font-label-caps text-label-caps text-outline">
                <tr>
                  <th className="py-2 pr-3">Provider</th>
                  <th className="py-2 pr-3">model_code</th>
                  <th className="py-2 pr-3">显示名</th>
                  <th className="py-2 pr-3">Context</th>
                  <th className="py-2 pr-3">启用</th>
                  <th className="py-2 pr-3 text-right">操作</th>
                </tr>
              </thead>
              <tbody>
                {models.map((m) => (
                  <tr
                    key={m.id}
                    className="border-t border-outline-variant/30 hover:bg-surface-container-high/40"
                  >
                    <td className="py-2 pr-3 font-data-mono text-[11px] text-tertiary">
                      {providerMap.get(m.provider_id)?.code ?? m.provider_id.slice(0, 8)}
                    </td>
                    <td className="py-2 pr-3 font-data-mono text-on-surface">{m.model_code}</td>
                    <td className="py-2 pr-3 text-on-surface-variant">{m.display_name ?? "—"}</td>
                    <td className="py-2 pr-3 font-data-mono text-[11px] tabular-nums text-on-surface-variant">
                      {m.context_window ?? "—"}
                    </td>
                    <td className="py-2 pr-3">
                      <Badge variant={m.enabled ? "success" : "outline"}>
                        {m.enabled ? "on" : "off"}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => testMutation.mutate(m.id)}
                          disabled={testMutation.isPending}
                          title="测试连通性"
                        >
                          <IconSymbol name="network_check" size={14} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => setEditTarget(m)}
                          title="编辑"
                        >
                          <IconSymbol name="edit" size={14} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-error hover:bg-error-container/30"
                          onClick={() => {
                            if (window.confirm(`删除 Model「${m.model_code}」？`)) {
                              deleteMutation.mutate(m.id);
                            }
                          }}
                          title="删除"
                        >
                          <IconSymbol name="delete" size={14} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
      <ModelEditDialog
        open={showCreate}
        onOpenChange={setShowCreate}
        mode="create"
        providers={providers}
        defaultProviderId={filterProvider !== "__all__" ? filterProvider : providers[0]?.id}
        onDone={() => {
          setShowCreate(false);
          qc.invalidateQueries({ queryKey: ["llm", "models"] });
        }}
      />
      <ModelEditDialog
        open={!!editTarget}
        onOpenChange={(o) => !o && setEditTarget(null)}
        mode="edit"
        providers={providers}
        model={editTarget ?? undefined}
        onDone={() => {
          setEditTarget(null);
          qc.invalidateQueries({ queryKey: ["llm", "models"] });
        }}
      />
    </Card>
  );
}

function ModelEditDialog({
  open,
  onOpenChange,
  mode,
  providers,
  model,
  defaultProviderId,
  onDone,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  mode: "create" | "edit";
  providers: LlmProvider[];
  model?: LlmModel;
  defaultProviderId?: string;
  onDone: () => void;
}) {
  const { toast } = useToast();
  const [providerId, setProviderId] = useState(model?.provider_id ?? defaultProviderId ?? "");
  const [modelCode, setModelCode] = useState(model?.model_code ?? "");
  const [displayName, setDisplayName] = useState(model?.display_name ?? "");
  const [contextWindow, setContextWindow] = useState<number | null>(model?.context_window ?? null);
  const [enabled, setEnabled] = useState(model?.enabled ?? true);

  useMemo(() => {
    if (open) {
      setProviderId(model?.provider_id ?? defaultProviderId ?? "");
      setModelCode(model?.model_code ?? "");
      setDisplayName(model?.display_name ?? "");
      setContextWindow(model?.context_window ?? null);
      setEnabled(model?.enabled ?? true);
    }
  }, [open, model, defaultProviderId]);

  const mutation = useMutation({
    mutationFn: () => {
      if (mode === "create") {
        const payload: LlmModelCreateRequest = {
          provider_id: providerId,
          model_code: modelCode.trim(),
          display_name: displayName.trim() || undefined,
          context_window: contextWindow ?? undefined,
          enabled,
        };
        return llm.createModel(payload);
      } else {
        if (!model) throw new Error("no model");
        const payload: LlmModelUpdateRequest = {
          display_name: displayName.trim() || undefined,
          context_window: contextWindow ?? undefined,
          enabled,
        };
        return llm.updateModel(model.id, payload);
      }
    },
    onSuccess: () => {
      toast({ title: mode === "create" ? "已创建" : "已保存", variant: "success" });
      onDone();
    },
    onError: (e) => toastErr(toast, "保存失败", e),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{mode === "create" ? "新增 Model" : "编辑 Model"}</DialogTitle>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-stack-md">
          <div className="col-span-2 space-y-1">
            <Label>Provider</Label>
            <Select value={providerId} onValueChange={setProviderId} disabled={mode === "edit"}>
              <SelectTrigger>
                <SelectValue placeholder="选择 Provider" />
              </SelectTrigger>
              <SelectContent>
                {providers.map((p) => (
                  <SelectItem key={p.id} value={p.id}>
                    {p.name} <span className="text-outline ml-1">· {p.code}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>model_code</Label>
            <Input
              value={modelCode}
              onChange={(e) => setModelCode(e.target.value)}
              disabled={mode === "edit"}
              placeholder="gpt-4o-mini / qwen-plus / …"
            />
          </div>
          <div className="space-y-1">
            <Label>显示名</Label>
            <Input value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>Context Window</Label>
            <Input
              type="number"
              value={contextWindow ?? ""}
              onChange={(e) =>
                setContextWindow(e.target.value === "" ? null : Number(e.target.value))
              }
            />
          </div>
          <div className="space-y-1">
            <Label>启用</Label>
            <div className="h-9 flex items-center">
              <Switch checked={enabled} onCheckedChange={setEnabled} />
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button
            onClick={() => mutation.mutate()}
            disabled={!providerId || !modelCode.trim() || mutation.isPending}
          >
            {mutation.isPending ? <Spinner /> : "保存"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ RoutingPanel ============ */

function RoutingPanel() {
  const qc = useQueryClient();
  const { toast } = useToast();
  const [selected, setSelected] = useState<LlmRoutingPolicy | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const policiesQuery = useQuery({
    queryKey: ["llm", "policies"],
    queryFn: () => llm.listRoutingPolicies(),
  });
  const modelsQuery = useQuery({
    queryKey: ["llm", "models"],
    queryFn: () => llm.listModels(),
  });

  const policies = policiesQuery.data ?? [];
  const models = modelsQuery.data ?? [];
  const modelMap = useMemo(() => new Map(models.map((m) => [m.id, m])), [models]);

  const candidatesQuery = useQuery({
    queryKey: ["llm", "candidates", selected?.id],
    queryFn: () => llm.listRoutingCandidates(selected!.id),
    enabled: !!selected,
  });

  const deletePolicyMutation = useMutation({
    mutationFn: (id: ID) => llm.deleteRoutingPolicy(id),
    onSuccess: () => {
      toast({ title: "已删除 Policy", variant: "success" });
      setSelected(null);
      qc.invalidateQueries({ queryKey: ["llm", "policies"] });
    },
    onError: (e) => toastErr(toast, "删除失败", e),
  });

  const togglePolicyMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: ID; enabled: boolean }) =>
      llm.updateRoutingPolicy(id, { enabled }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["llm", "policies"] });
    },
    onError: (e) => toastErr(toast, "更新失败", e),
  });

  return (
    <div className="grid grid-cols-12 gap-gutter">
      {/* 左：Policy 列表 */}
      <Card className="col-span-12 lg:col-span-5">
        <CardHeader>
          <CardTitle>
            <IconSymbol name="alt_route" size={18} className="text-primary" />
            Policies · {policies.length}
          </CardTitle>
          <Button variant="primary" size="sm" onClick={() => setShowCreate(true)}>
            <IconSymbol name="add" size={14} />
            新增
          </Button>
        </CardHeader>
        <CardContent>
          {policiesQuery.isLoading ? (
            <Spinner />
          ) : policies.length === 0 ? (
            <EmptyState
              icon="alt_route"
              title="尚无 Routing Policy"
              description="新增一条策略以路由特定 task_type + mode 到 fallback 候选链。"
            />
          ) : (
            <ul className="space-y-1.5">
              {policies.map((p) => (
                <li key={p.id}>
                  <button
                    type="button"
                    onClick={() => setSelected(p)}
                    className={cn(
                      "w-full text-left p-stack-sm rounded border transition-colors",
                      selected?.id === p.id
                        ? "border-primary/60 bg-primary/10"
                        : "border-outline-variant/30 hover:bg-surface-container-high/40",
                    )}
                  >
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge variant="primary">{p.task_type}</Badge>
                      {p.mode && <Badge variant="outline">{p.mode}</Badge>}
                      <Badge
                        variant={
                          p.action_type === "deny"
                            ? "error"
                            : p.action_type === "inherit"
                              ? "outline"
                              : "secondary"
                        }
                      >
                        {p.action_type}
                      </Badge>
                      <span className="font-data-mono text-[11px] text-outline ml-auto">
                        prio {p.priority}
                      </span>
                    </div>
                    {p.notes && (
                      <p className="font-body-sm text-[12px] text-on-surface-variant mt-1 line-clamp-1">
                        {p.notes}
                      </p>
                    )}
                    <div className="flex items-center justify-between mt-1.5">
                      <span className="font-data-mono text-[10px] text-outline">
                        {p.project_id ? `proj ${p.project_id.slice(0, 8)}…` : "全局"}
                      </span>
                      <Switch
                        checked={p.enabled}
                        onCheckedChange={(en) =>
                          togglePolicyMutation.mutate({ id: p.id, enabled: en })
                        }
                        onClick={(e) => e.stopPropagation()}
                      />
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {/* 右：选中 Policy 的 Candidate + Resolve Preview */}
      <div className="col-span-12 lg:col-span-7 space-y-margin">
        <Card>
          <CardHeader>
            <CardTitle>
              <IconSymbol name="layers" size={18} className="text-secondary-fixed" />
              Candidates · {candidatesQuery.data?.length ?? 0}
            </CardTitle>
            {selected && (
              <Button
                size="sm"
                variant="ghost"
                className="text-error hover:bg-error-container/30"
                onClick={() => {
                  if (window.confirm("删除该 Policy（含其 candidates）？")) {
                    deletePolicyMutation.mutate(selected.id);
                  }
                }}
              >
                <IconSymbol name="delete" size={14} />
                删除 Policy
              </Button>
            )}
          </CardHeader>
          <CardContent>
            {!selected ? (
              <EmptyState
                icon="touch_app"
                title="请在左侧选择一条 Policy"
                description="然后即可在右侧查看与编辑其 fallback 候选链。"
              />
            ) : candidatesQuery.isLoading ? (
              <Spinner />
            ) : (
              <CandidateEditor
                policy={selected}
                candidates={candidatesQuery.data ?? []}
                models={models}
                modelMap={modelMap}
              />
            )}
          </CardContent>
        </Card>

        <ResolvePreviewCard />
      </div>

      <PolicyCreateDialog
        open={showCreate}
        onOpenChange={setShowCreate}
        onDone={() => {
          setShowCreate(false);
          qc.invalidateQueries({ queryKey: ["llm", "policies"] });
        }}
      />
    </div>
  );
}

function CandidateEditor({
  policy,
  candidates,
  models,
  modelMap,
}: {
  policy: LlmRoutingPolicy;
  candidates: LlmRoutingCandidate[];
  models: LlmModel[];
  modelMap: Map<string, LlmModel>;
}) {
  const qc = useQueryClient();
  const { toast } = useToast();
  const [newModelId, setNewModelId] = useState<string>("");
  const [newWeight, setNewWeight] = useState<number>(1);

  const sorted = useMemo(() => [...candidates].sort((a, b) => a.position - b.position), [candidates]);

  const addMutation = useMutation({
    mutationFn: () =>
      llm.createRoutingCandidate({
        policy_id: policy.id,
        model_id: newModelId,
        position: candidates.length,
        weight: newWeight,
        enabled: true,
      }),
    onSuccess: () => {
      toast({ title: "已添加候选", variant: "success" });
      setNewModelId("");
      qc.invalidateQueries({ queryKey: ["llm", "candidates", policy.id] });
    },
    onError: (e) => toastErr(toast, "添加失败", e),
  });

  const removeMutation = useMutation({
    mutationFn: (id: ID) => llm.deleteRoutingCandidate(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["llm", "candidates", policy.id] });
    },
    onError: (e) => toastErr(toast, "删除失败", e),
  });

  return (
    <div className="space-y-stack-md">
      {sorted.length === 0 ? (
        <p className="font-body-sm text-body-sm text-outline italic">尚无候选模型</p>
      ) : (
        <ol className="space-y-stack-sm">
          {sorted.map((c, idx) => {
            const model = modelMap.get(c.model_id);
            return (
              <li
                key={c.id}
                className="flex items-center gap-stack-md p-stack-sm rounded border border-outline-variant/30 bg-surface-container/40"
              >
                <span className="font-data-mono text-[11px] text-outline w-6 text-center">
                  #{idx + 1}
                </span>
                <div className="flex-1 min-w-0">
                  <div className="font-data-mono text-body-sm text-on-surface truncate">
                    {model?.model_code ?? c.model_id.slice(0, 12)}
                  </div>
                  <div className="font-body-sm text-[11px] text-outline">
                    {model?.display_name ?? "—"}
                  </div>
                </div>
                <Badge variant="outline">w {c.weight ?? 1}</Badge>
                <Button
                  size="sm"
                  variant="ghost"
                  className="text-error hover:bg-error-container/30"
                  onClick={() => removeMutation.mutate(c.id)}
                  disabled={removeMutation.isPending}
                >
                  <IconSymbol name="delete" size={14} />
                </Button>
              </li>
            );
          })}
        </ol>
      )}
      <div className="flex items-center gap-stack-sm pt-2 border-t border-outline-variant/30">
        <Select value={newModelId} onValueChange={setNewModelId}>
          <SelectTrigger className="flex-1">
            <SelectValue placeholder="选择 Model 加入候选链" />
          </SelectTrigger>
          <SelectContent>
            {models.map((m) => (
              <SelectItem key={m.id} value={m.id}>
                {m.model_code}
                {m.display_name && (
                  <span className="text-outline ml-1">· {m.display_name}</span>
                )}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Input
          type="number"
          min={0}
          step={0.5}
          value={newWeight}
          onChange={(e) => setNewWeight(Number(e.target.value) || 1)}
          className="w-20"
        />
        <Button
          variant="primary"
          size="sm"
          onClick={() => addMutation.mutate()}
          disabled={!newModelId || addMutation.isPending}
        >
          <IconSymbol name="add" size={14} />
          添加
        </Button>
      </div>
    </div>
  );
}

function PolicyCreateDialog({
  open,
  onOpenChange,
  onDone,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onDone: () => void;
}) {
  const { toast } = useToast();
  const [taskType, setTaskType] = useState<LlmTaskType>("simulation_decision");
  const [mode, setMode] = useState<LlmMode | "__none__">("__none__");
  const [actionType, setActionType] = useState<RoutingActionType>("route");
  const [priority, setPriority] = useState(100);
  const [notes, setNotes] = useState("");

  const mutation = useMutation({
    mutationFn: () => {
      const payload: LlmRoutingPolicyCreateRequest = {
        task_type: taskType,
        mode: mode === "__none__" ? undefined : (mode as LlmMode),
        action_type: actionType,
        priority,
        enabled: true,
        notes: notes.trim() || undefined,
      };
      return llm.createRoutingPolicy(payload);
    },
    onSuccess: () => {
      toast({ title: "已创建 Policy", variant: "success" });
      onDone();
    },
    onError: (e) => toastErr(toast, "创建失败", e),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>新增 Routing Policy</DialogTitle>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-stack-md">
          <div className="space-y-1">
            <Label>task_type</Label>
            <Select value={taskType} onValueChange={(v) => setTaskType(v as LlmTaskType)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {TASK_TYPES.map((t) => (
                  <SelectItem key={t} value={t}>
                    {t}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>mode</Label>
            <Select value={mode} onValueChange={(v) => setMode(v as typeof mode)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="__none__">（任意）</SelectItem>
                <SelectItem value="fast">fast</SelectItem>
                <SelectItem value="balanced">balanced</SelectItem>
                <SelectItem value="deep">deep</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>action_type</Label>
            <Select value={actionType} onValueChange={(v) => setActionType(v as RoutingActionType)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="route">route — 路由到候选</SelectItem>
                <SelectItem value="inherit">inherit — 沿用更高优先级</SelectItem>
                <SelectItem value="deny">deny — 禁止</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>priority（越小越优先）</Label>
            <Input
              type="number"
              value={priority}
              onChange={(e) => setPriority(Number(e.target.value) || 100)}
            />
          </div>
          <div className="col-span-2 space-y-1">
            <Label>notes</Label>
            <Input value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button onClick={() => mutation.mutate()} disabled={mutation.isPending}>
            {mutation.isPending ? <Spinner /> : "创建"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function ResolvePreviewCard() {
  const { toast } = useToast();
  const [taskType, setTaskType] = useState<LlmTaskType>("simulation_decision");
  const [mode, setMode] = useState<LlmMode>("balanced");
  const [includeDisabled, setIncludeDisabled] = useState(false);

  const mutation = useMutation({
    mutationFn: () =>
      llm.resolveRoutingPreview({
        task_type: taskType,
        mode,
        include_disabled_policies: includeDisabled,
      }),
    onError: (e) => toastErr(toast, "解析失败", e),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <IconSymbol name="rule" size={18} className="text-tertiary" />
          Resolve 预览
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-stack-md">
        <div className="grid grid-cols-3 gap-stack-md">
          <div className="space-y-1">
            <Label>task_type</Label>
            <Select value={taskType} onValueChange={(v) => setTaskType(v as LlmTaskType)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {TASK_TYPES.map((t) => (
                  <SelectItem key={t} value={t}>
                    {t}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>mode</Label>
            <Select value={mode} onValueChange={(v) => setMode(v as LlmMode)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="fast">fast</SelectItem>
                <SelectItem value="balanced">balanced</SelectItem>
                <SelectItem value="deep">deep</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>含禁用</Label>
            <div className="h-9 flex items-center">
              <Switch checked={includeDisabled} onCheckedChange={setIncludeDisabled} />
            </div>
          </div>
        </div>
        <Button onClick={() => mutation.mutate()} disabled={mutation.isPending}>
          <IconSymbol name="play_arrow" size={14} />
          模拟解析
        </Button>
        {mutation.data && (
          <CodeBlock language="json" className="text-[11px] max-h-72">
            {JSON.stringify(mutation.data, null, 2)}
          </CodeBlock>
        )}
      </CardContent>
    </Card>
  );
}

/* ============ helpers ============ */

function toastErr(
  toast: ReturnType<typeof useToast>["toast"],
  title: string,
  err: unknown,
) {
  toast({
    title,
    description: err instanceof ApiError ? err.message : (err as Error).message,
    variant: "error",
  });
}
