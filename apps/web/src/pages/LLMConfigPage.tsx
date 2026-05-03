import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { Plus, Loader2, Trash2, AlertTriangle, Pencil, Cable, Wifi, Boxes, Route, Globe2 } from "lucide-react";
import { confirm as confirmDialog } from "@/lib/confirm";
import { toastApiError, formatApiError } from "@/lib/errors";
import {
  api,
  type LLMProviderItem,
  type LLMModelItem,
  type LLMModelConnectivityResult,
  type LLMResolvePreviewResponse,
  type LLMRoutingCandidateItem,
  type LLMRoutingPolicyItem,
} from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ProviderBrandAvatar } from "@/components/llm/ProviderBrand";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

/** 与业务主流程对齐的路由块（抽取 → 角色 → 仿真 → 报告） */
const FLOW_GROUPS: { id: string; title: string; subtitle: string; tasks: readonly string[] }[] = [
  { id: "graph", title: "图谱与抽取", subtitle: "材料结构化抽取、图谱增量评判，对应项目主图谱与事件线。", tasks: ["extract", "graph_judge"] },
  { id: "roles", title: "角色与对话", subtitle: "Agent 初始化、多角色对话与人设相关推理。", tasks: ["agent_init", "dialogue"] },
  { id: "sim", title: "仿真推演", subtitle: "仿真回合内的决策、计划与反思链路。", tasks: ["simulation_decision", "simulation_plan", "simulation_reflection"] },
  { id: "report", title: "报告与问答", subtitle: "报告生成与基于材料/仿真的多轮问答。", tasks: ["report_builder", "report_chat"] },
];

const ALL_MAIN_TASK_TYPES: string[] = Array.from(new Set(FLOW_GROUPS.flatMap((g) => [...g.tasks])));

const PROVIDER_TRANSPORT_OPTIONS = [
  { value: "openai_compatible", label: "OpenAI Compatible" },
  { value: "anthropic", label: "Anthropic" },
  { value: "gemini", label: "Gemini" },
  { value: "azure_openai", label: "Azure OpenAI" },
  { value: "ollama", label: "Ollama" },
  { value: "custom", label: "Custom" },
] as const;

const PROVIDER_ENDPOINT_OPTIONS = [
  { value: "chat_completions", label: "chat_completions" },
  { value: "messages", label: "messages" },
  { value: "generate_content", label: "generate_content" },
  { value: "ollama_generate", label: "ollama_generate" },
] as const;

const PROVIDER_STATUS_FILTER_OPTIONS = [
  { value: "all", label: "全部状态" },
  { value: "enabled", label: "仅启用" },
  { value: "disabled", label: "仅禁用" },
  { value: "no_key", label: "缺少 Key" },
  { value: "degraded", label: "健康异常" },
] as const;

const PROVIDER_TRANSPORT_PRESET: Record<string, { provider_kind: string; endpoint_type: string; base_url: string }> = {
  openai_compatible: {
    provider_kind: "openai_compatible",
    endpoint_type: "chat_completions",
    base_url: "",
  },
  anthropic: {
    provider_kind: "anthropic",
    endpoint_type: "messages",
    base_url: "https://api.anthropic.com/v1",
  },
  gemini: {
    provider_kind: "gemini",
    endpoint_type: "generate_content",
    base_url: "https://generativelanguage.googleapis.com/v1beta",
  },
  azure_openai: {
    provider_kind: "azure_openai",
    endpoint_type: "chat_completions",
    base_url: "",
  },
  ollama: {
    provider_kind: "ollama",
    endpoint_type: "ollama_generate",
    base_url: "http://127.0.0.1:11434",
  },
  custom: {
    provider_kind: "custom",
    endpoint_type: "chat_completions",
    base_url: "",
  },
};

const ROUTING_MODE_PRESETS = [
  { mode: "fast", label: "Fast" },
  { mode: "long_context", label: "Long context" },
  { mode: "balanced", label: "Balanced" },
  { mode: "default", label: "Default" },
] as const;

export default function LLMConfigPage() {
  const [providers, setProviders] = useState<LLMProviderItem[]>([]);
  const [models, setModels] = useState<LLMModelItem[]>([]);
  const [policies, setPolicies] = useState<LLMRoutingPolicyItem[]>([]);
  const [routingCandidates, setRoutingCandidates] = useState<LLMRoutingCandidateItem[]>([]);
  const [activeTab, setActiveTab] = useState<"workflow" | "stack" | "registry">("workflow");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const fetchConfigData = async () => Promise.all([
    api.listProviders(),
    api.listModels(),
    api.listRoutingPolicies(),
    api.listRoutingCandidates(),
  ]);

  const load = async (opts?: { silent?: boolean }) => {
    if (opts?.silent) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    try {
      const [p, m, r, c] = await fetchConfigData();
      setProviders(p); setModels(m); setPolicies(r); setRoutingCandidates(c);
    } catch (e) { console.error(e); }
    if (opts?.silent) {
      setRefreshing(false);
    } else {
      setLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const [p, m, r, c] = await fetchConfigData();
        if (cancelled) return;
        setProviders(p);
        setModels(m);
        setPolicies(r);
        setRoutingCandidates(c);
      } catch (e) {
        console.error(e);
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading && providers.length === 0 && models.length === 0 && policies.length === 0) {
    return <div className="flex justify-center py-20"><Loader2 className="w-6 h-6 animate-spin text-emerald-500" /></div>;
  }

  const enabledProviders = providers.filter((item) => item.enabled);
  const enabledModels = models.filter((item) => item.enabled);
  const globalPolicyCount = policies.filter((x) => x.project_id === null && x.enabled).length;

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <header className="mb-8 space-y-6">
        <div className="space-y-2">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">LLM 与路由</h1>
          <p className="text-sm text-muted-foreground max-w-3xl leading-relaxed">
            先按业务链路确定“谁负责什么”，再维护供应商、模型和行级策略。页面分成三个层面：主流程路由、模型栈、策略明细。
          </p>
          <p className="text-[12px] text-muted-foreground/80 max-w-3xl flex items-center gap-2">
            <span className="inline-block h-1 w-1 rounded-full bg-emerald-500" />
            先看流程分工，再看资源供给，最后才看底层策略行，减少在长表单里来回跳转。
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <ConfigStatCard
            icon={Boxes}
            label="可用资源"
            value={`${enabledProviders.length} 个供应商 / ${enabledModels.length} 个模型`}
            hint="这里只统计当前启用项。"
          />
          <ConfigStatCard
            icon={Route}
            label="全局路由"
            value={`${globalPolicyCount} 条策略`}
            hint="project 维度未覆盖时，会优先命中这些全局规则。"
          />
          <ConfigStatCard
            icon={Globe2}
            label="品牌渲染"
            value="网络 Logo + 本地回退"
            hint="优先使用 Simple Icons CDN，失败时回退为字母徽标。"
          />
        </div>
      </header>

      <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as "workflow" | "stack" | "registry")}>
        <TabsList className="mb-6 h-auto w-full justify-start gap-0 rounded-none border-b border-border bg-transparent p-0">
          <TabsTrigger
            value="workflow"
            className="rounded-none border-b-2 border-transparent px-4 py-2.5 text-sm data-[state=active]:border-emerald-500 data-[state=active]:bg-transparent data-[state=active]:shadow-none transition-colors"
          >
            主流程路由
          </TabsTrigger>
          <TabsTrigger
            value="stack"
            className="rounded-none border-b-2 border-transparent px-4 py-2.5 text-sm data-[state=active]:border-emerald-500 data-[state=active]:bg-transparent data-[state=active]:shadow-none transition-colors"
          >
            供应商与模型
            <span className="ml-2 text-muted-foreground font-mono text-[10px]">{providers.length}/{models.length}</span>
          </TabsTrigger>
          <TabsTrigger
            value="registry"
            className="rounded-none border-b-2 border-transparent px-4 py-2.5 text-sm data-[state=active]:border-emerald-500 data-[state=active]:bg-transparent data-[state=active]:shadow-none transition-colors"
          >
            策略明细
            <span className="ml-2 text-muted-foreground font-mono text-[10px]">{policies.filter((x) => x.project_id === null).length}</span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="workflow">
          <PolicySection
            variant="workflow"
            providers={providers}
            models={models}
            policies={policies}
            candidates={routingCandidates}
            onRefresh={() => load({ silent: true })}
          />
        </TabsContent>

        <TabsContent value="stack" className="space-y-6">
          <div className="space-y-10">
            <section className="space-y-4">
              <div className="space-y-1">
                <div className="flex items-baseline gap-3">
                  <h2 className="text-base font-semibold text-foreground">供应商</h2>
                  <div className="h-px flex-1 bg-border" />
                </div>
                <p className="text-xs text-muted-foreground">维护入口、密钥与启停状态，并可直接用该供应商下的启用模型做连通探测。</p>
              </div>
              <ProviderSection providers={providers} models={models} onRefresh={() => load({ silent: true })} />
            </section>
            <section className="space-y-4">
              <div className="space-y-1">
                <div className="flex items-baseline gap-3">
                  <h2 className="text-base font-semibold text-foreground">模型</h2>
                  <div className="h-px flex-1 bg-border" />
                </div>
                <p className="text-xs text-muted-foreground">模型归属于供应商，可补充模型族、上下文长度，并做单模型探活。</p>
              </div>
              <ModelSection providers={providers} models={models} onRefresh={() => load({ silent: true })} />
            </section>
          </div>
        </TabsContent>

        <TabsContent value="registry">
          <PolicySection
            variant="registry"
            providers={providers}
            models={models}
            policies={policies}
            candidates={routingCandidates}
            onRefresh={() => load({ silent: true })}
          />
        </TabsContent>
      </Tabs>
      {refreshing && (
        <div className="fixed right-6 bottom-6 flex items-center gap-2 rounded-full border border-border/70 bg-background/95 px-3.5 py-2 text-xs text-muted-foreground shadow-md backdrop-blur transition-opacity duration-200">
          <Loader2 className="h-3 w-3 animate-spin text-emerald-500" />
          <span>正在同步配置</span>
        </div>
      )}
    </div>
  );
}

type ModelConnectivityUi =
  | { kind: "result"; result: LLMModelConnectivityResult; at: number }
  | { kind: "error"; message: string; at: number };

function ProviderSection({
  providers,
  models,
  onRefresh,
}: {
  providers: LLMProviderItem[];
  models: LLMModelItem[];
  onRefresh: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<LLMProviderItem | null>(null);
  const [editForm, setEditForm] = useState({
    display_name: "",
    transport_kind: "openai_compatible",
    endpoint_type: "chat_completions",
    base_url: "",
    api_key: "",
  });
  const [form, setForm] = useState({
    provider_code: "",
    display_name: "",
    transport_kind: "openai_compatible",
    endpoint_type: "chat_completions",
    base_url: "",
    api_key: "",
  });
  const [probeByPid, setProbeByPid] = useState<Record<string, ModelConnectivityUi>>({});
  const [probingId, setProbingId] = useState<string | null>(null);
  const [switchingId, setSwitchingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<(typeof PROVIDER_STATUS_FILTER_OPTIONS)[number]["value"]>("all");
  const [transportFilter, setTransportFilter] = useState<string>("all");
  const [feedback, setFeedback] = useState<{ kind: "ok" | "error" | "info"; message: string } | null>(null);

  const firstEnabledModel = (providerId: string) =>
    models.find((m) => m.provider_id === providerId && m.enabled);

  const modelStatsByProvider = useMemo(() => {
    const map = new Map<string, { total: number; enabled: number }>();
    for (const model of models) {
      if (!model.provider_id) continue;
      const cur = map.get(model.provider_id) ?? { total: 0, enabled: 0 };
      cur.total += 1;
      if (model.enabled) cur.enabled += 1;
      map.set(model.provider_id, cur);
    }
    return map;
  }, [models]);

  const summary = useMemo(() => {
    const enabled = providers.filter((p) => p.enabled).length;
    const noKey = providers.filter((p) => p.transport_kind !== "ollama" && !p.api_key_masked).length;
    const unhealthy = providers.filter((p) => {
      const health = String(p.health_status || "unknown").toLowerCase();
      return health !== "ok" && health !== "unknown";
    }).length;
    const withModels = providers.filter((p) => (modelStatsByProvider.get(p.id)?.total ?? 0) > 0).length;
    return { enabled, noKey, unhealthy, withModels };
  }, [providers, modelStatsByProvider]);

  const filteredProviders = useMemo(() => {
    const q = search.trim().toLowerCase();
    return [...providers]
      .filter((p) => {
        if (q) {
          const joined = `${p.provider_code} ${p.display_name} ${p.base_url ?? ""}`.toLowerCase();
          if (!joined.includes(q)) return false;
        }
        if (transportFilter !== "all" && p.transport_kind !== transportFilter) return false;
        if (statusFilter === "enabled" && !p.enabled) return false;
        if (statusFilter === "disabled" && p.enabled) return false;
        if (statusFilter === "no_key" && (p.transport_kind === "ollama" || p.api_key_masked)) return false;
        if (statusFilter === "degraded") {
          const health = String(p.health_status || "unknown").toLowerCase();
          if (health === "ok" || health === "unknown") return false;
        }
        return true;
      })
      .sort((a, b) => {
        if (a.enabled !== b.enabled) return a.enabled ? -1 : 1;
        return a.display_name.localeCompare(b.display_name);
      });
  }, [providers, search, transportFilter, statusFilter]);

  const applyCreateTransportPreset = (transportKind: string) => {
    const preset = PROVIDER_TRANSPORT_PRESET[transportKind] ?? PROVIDER_TRANSPORT_PRESET.openai_compatible;
    setForm((prev) => ({
      ...prev,
      transport_kind: transportKind,
      endpoint_type: preset.endpoint_type,
      base_url: prev.base_url.trim() ? prev.base_url : preset.base_url,
    }));
  };

  const applyEditTransportPreset = (transportKind: string) => {
    const preset = PROVIDER_TRANSPORT_PRESET[transportKind] ?? PROVIDER_TRANSPORT_PRESET.openai_compatible;
    setEditForm((prev) => ({
      ...prev,
      transport_kind: transportKind,
      endpoint_type: preset.endpoint_type,
      base_url: prev.base_url.trim() ? prev.base_url : preset.base_url,
    }));
  };

  const setProviderProbe = (providerId: string, payload: ModelConnectivityUi) => {
    setProbeByPid((prev) => ({ ...prev, [providerId]: payload }));
  };

  const probeProvider = (p: LLMProviderItem) => {
    const m = firstEnabledModel(p.id);
    if (!m) {
      setProviderProbe(p.id, {
        kind: "error",
        message: "该供应商下没有已启用模型，请先在「模型」区添加或启用。",
        at: Date.now(),
      });
      return;
    }
    setProbingId(p.id);
    void (async () => {
      try {
        const r = await api.testModelConnectivity(m.id);
        setProviderProbe(p.id, { kind: "result", result: r, at: Date.now() });
      } catch (e) {
        setProviderProbe(p.id, { kind: "error", message: formatApiError(e), at: Date.now() });
      } finally {
        setProbingId(null);
      }
    })();
  };

  const handleCreate = async () => {
    const providerCode = form.provider_code.trim();
    const displayName = form.display_name.trim();
    if (!providerCode || !displayName) return;
    if (!/^[a-zA-Z0-9][a-zA-Z0-9_-]{1,63}$/.test(providerCode)) {
      setFeedback({ kind: "error", message: "供应商编码仅允许字母、数字、_、-，且长度 2-64。" });
      return;
    }
    const preset = PROVIDER_TRANSPORT_PRESET[form.transport_kind] ?? PROVIDER_TRANSPORT_PRESET.openai_compatible;
    await api.createProvider({
      provider_code: providerCode,
      display_name: displayName,
      provider_kind: preset.provider_kind,
      transport_kind: form.transport_kind,
      endpoint_type: form.endpoint_type,
      base_url: form.base_url.trim() || undefined,
      api_key: form.api_key.trim() || undefined,
      enabled: true,
    });
    setOpen(false);
    setFeedback({ kind: "ok", message: `供应商 ${displayName} 已创建。` });
    setForm({
      provider_code: "",
      display_name: "",
      transport_kind: "openai_compatible",
      endpoint_type: "chat_completions",
      base_url: "",
      api_key: "",
    });
    await onRefresh();
  };

  const toggleEnabled = async (p: LLMProviderItem) => {
    setSwitchingId(p.id);
    await api.updateProvider(p.id, { enabled: !p.enabled });
    await onRefresh();
    setSwitchingId(null);
  };

  const openEdit = (p: LLMProviderItem) => {
    setEditTarget(p);
    setEditForm({
      display_name: p.display_name,
      transport_kind: p.transport_kind || "openai_compatible",
      endpoint_type: p.endpoint_type || "chat_completions",
      base_url: p.base_url || "",
      api_key: "",
    });
    setEditOpen(true);
  };

  const saveEdit = async () => {
    if (!editTarget) return;
    try {
      const payload: {
        display_name: string;
        base_url: string | null;
        provider_kind: string;
        transport_kind: string;
        endpoint_type: string;
        api_key?: string;
      } = {
        display_name: editForm.display_name.trim() || editTarget.display_name,
        base_url: editForm.base_url.trim() || null,
        provider_kind: (PROVIDER_TRANSPORT_PRESET[editForm.transport_kind] ?? PROVIDER_TRANSPORT_PRESET.openai_compatible).provider_kind,
        transport_kind: editForm.transport_kind,
        endpoint_type: editForm.endpoint_type,
      };
      if (editForm.api_key.trim()) payload.api_key = editForm.api_key.trim();
      await api.updateProvider(editTarget.id, payload as Parameters<typeof api.updateProvider>[1]);
      setEditOpen(false);
      setEditTarget(null);
      setFeedback({ kind: "ok", message: "供应商信息已更新。" });
      await onRefresh();
    } catch (e) {
      setFeedback({ kind: "error", message: formatApiError(e) });
    }
  };

  const removeProvider = async (p: LLMProviderItem) => {
    const ok = await confirmDialog({
      title: `确认删除供应商「${p.display_name}」？`,
      description: "同时删除其下所有模型和关联的路由规则。删除后无法恢复。",
      danger: true,
      confirmText: "删除供应商",
    });
    if (!ok) return;
    setDeletingId(p.id);
    try {
      await api.deleteProvider(p.id);
      setFeedback({ kind: "ok", message: `已删除供应商 ${p.display_name}。` });
      await onRefresh();
    } finally {
      setDeletingId(null);
    }
  };

  const feedbackClass =
    feedback?.kind === "error"
      ? "border-destructive/35 bg-destructive/10 text-destructive"
      : feedback?.kind === "ok"
        ? "border-emerald-500/35 bg-emerald-500/10 text-foreground"
        : "border-border/70 bg-muted/30 text-foreground";

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-border/80 bg-background">
        <div className="px-4 py-4 border-b border-border/70 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="text-sm font-semibold">供应商工作台</div>
            <div className="text-xs text-muted-foreground mt-1">
              管理入口、密钥、健康状态，并在行内完成连通测试与启停。
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <Button size="sm" className="h-8 bg-emerald-600 hover:bg-emerald-700 text-white">
                  <Plus className="w-4 h-4 mr-1.5" /> 添加供应商
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader><DialogTitle>添加 LLM 供应商</DialogTitle></DialogHeader>
                <div className="space-y-4 pt-2">
                  <Input
                    placeholder="供应商编码（如 openrouter / deepseek）"
                    value={form.provider_code}
                    onChange={(e) => setForm((p) => ({ ...p, provider_code: e.target.value }))}
                  />
                  <Input
                    placeholder="显示名称"
                    value={form.display_name}
                    onChange={(e) => setForm((p) => ({ ...p, display_name: e.target.value }))}
                  />
                  <Select value={form.transport_kind} onValueChange={applyCreateTransportPreset}>
                    <SelectTrigger><SelectValue placeholder="Transport" /></SelectTrigger>
                    <SelectContent>
                      {PROVIDER_TRANSPORT_OPTIONS.map((item) => (
                        <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Select value={form.endpoint_type} onValueChange={(v) => setForm((p) => ({ ...p, endpoint_type: v }))}>
                    <SelectTrigger><SelectValue placeholder="Endpoint Type" /></SelectTrigger>
                    <SelectContent>
                      {PROVIDER_ENDPOINT_OPTIONS.map((item) => (
                        <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Input
                    placeholder="Base URL（可空）"
                    value={form.base_url}
                    onChange={(e) => setForm((p) => ({ ...p, base_url: e.target.value }))}
                  />
                  <Input
                    placeholder="API Key（Ollama 可留空）"
                    type="password"
                    value={form.api_key}
                    onChange={(e) => setForm((p) => ({ ...p, api_key: e.target.value }))}
                  />
                  <Button onClick={() => { void handleCreate(); }} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">
                    创建
                  </Button>
                </div>
              </DialogContent>
            </Dialog>
          </div>
        </div>

        <div className="px-4 py-3 border-b border-border/70 grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_180px_200px_auto] gap-2 md:items-center">
          <Input
            placeholder="搜索：供应商名 / 编码 / Base URL"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Select value={statusFilter} onValueChange={(v) => setStatusFilter(v as (typeof PROVIDER_STATUS_FILTER_OPTIONS)[number]["value"])}>
            <SelectTrigger><SelectValue placeholder="状态过滤" /></SelectTrigger>
            <SelectContent>
              {PROVIDER_STATUS_FILTER_OPTIONS.map((item) => (
                <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={transportFilter} onValueChange={setTransportFilter}>
            <SelectTrigger><SelectValue placeholder="Transport 过滤" /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部 Transport</SelectItem>
              {PROVIDER_TRANSPORT_OPTIONS.map((item) => (
                <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <div className="text-xs text-muted-foreground text-right">
            显示 {filteredProviders.length} / {providers.length}
          </div>
        </div>

        <div className="px-4 py-2 border-b border-border/70 flex flex-wrap items-center gap-2 text-xs">
          <Badge variant="outline">启用 {summary.enabled}</Badge>
          <Badge variant="outline">已绑定模型 {summary.withModels}</Badge>
          <Badge variant={summary.noKey > 0 ? "destructive" : "outline"}>缺少 Key {summary.noKey}</Badge>
          <Badge variant={summary.unhealthy > 0 ? "destructive" : "outline"}>健康异常 {summary.unhealthy}</Badge>
        </div>

        {feedback && (
          <div className={`mx-4 mt-3 rounded-lg border px-3 py-2 text-xs ${feedbackClass}`}>
            {feedback.message}
          </div>
        )}

        <div className="mt-3">
          <div className="hidden md:grid md:grid-cols-[minmax(0,2.1fr)_minmax(0,1.3fr)_auto] gap-3 px-4 pb-2 text-[11px] text-muted-foreground">
            <div>供应商</div>
            <div>状态与模型</div>
            <div className="text-right">操作</div>
          </div>

          {filteredProviders.length === 0 ? (
            <div className="px-4 py-12 text-center text-sm text-muted-foreground">无匹配供应商</div>
          ) : (
            <div className="divide-y divide-border/70">
              {filteredProviders.map((p) => {
                const conn = probeByPid[p.id];
                const stats = modelStatsByProvider.get(p.id) ?? { total: 0, enabled: 0 };
                const keyOptional = p.transport_kind === "ollama";
                const hasKey = keyOptional || Boolean(p.api_key_masked);
                const health = String(p.health_status || "unknown").toLowerCase();
                const m0 = firstEnabledModel(p.id);
                return (
                  <div key={p.id} className="transition-colors hover:bg-muted/30">
                    <div className="grid gap-3 px-4 py-3 md:grid-cols-[minmax(0,2.1fr)_minmax(0,1.3fr)_auto] md:items-center">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 min-w-0">
                          <ProviderBrandAvatar providerCode={p.provider_code} displayName={p.display_name} size={30} />
                          <span className="font-medium truncate">{p.display_name}</span>
                          <Badge variant="outline" className="text-[10px] font-mono">{p.provider_code}</Badge>
                        </div>
                        <div className="mt-1 flex flex-wrap items-center gap-1.5">
                          <Badge variant="secondary" className="text-[10px]">{p.transport_kind}</Badge>
                          <Badge variant="outline" className="text-[10px]">{p.endpoint_type}</Badge>
                          <Badge variant={hasKey ? "outline" : "destructive"} className="text-[10px]">
                            {keyOptional ? "Key 可选" : hasKey ? "Key 已配置" : "Key 缺失"}
                          </Badge>
                          <Badge
                            variant={health === "ok" ? "default" : health === "unknown" ? "outline" : "destructive"}
                            className={health === "ok" ? "text-[10px] bg-emerald-600/90 hover:bg-emerald-600" : "text-[10px]"}
                          >
                            健康：{health}
                          </Badge>
                        </div>
                        {p.base_url && (
                          <div className="mt-1 text-[11px] text-muted-foreground font-mono truncate">{p.base_url}</div>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={p.enabled ? "default" : "outline"} className={p.enabled ? "bg-emerald-600/90 hover:bg-emerald-600" : ""}>
                          {p.enabled ? "启用" : "禁用"}
                        </Badge>
                        <div className="text-xs text-muted-foreground">
                          模型 {stats.enabled}/{stats.total}
                        </div>
                        {conn && conn.kind === "result" && (
                          <Badge variant={conn.result.ok ? "outline" : "destructive"} className="text-[10px]">
                            {conn.result.ok ? "连通 OK" : "连通失败"}
                          </Badge>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center justify-start md:justify-end gap-1.5">
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          className="h-8 px-2"
                          disabled={probingId === p.id || !p.enabled}
                          title={m0 ? `使用 ${m0.model_code}` : "需先有已启用模型"}
                          onClick={() => probeProvider(p)}
                        >
                          {probingId === p.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wifi className="w-3.5 h-3.5" />}
                        </Button>
                        <Button variant="outline" size="sm" className="h-8 px-2" onClick={() => openEdit(p)}>
                          <Pencil className="w-3.5 h-3.5 mr-1" /> 编辑
                        </Button>
                        <Switch
                          checked={p.enabled}
                          disabled={switchingId === p.id}
                          onCheckedChange={() => { void toggleEnabled(p); }}
                        />
                        <Button
                          variant="ghost"
                          size="icon"
                          disabled={deletingId === p.id}
                          className="h-7 w-7 text-muted-foreground hover:text-destructive"
                          onClick={() => { void removeProvider(p); }}
                        >
                          {deletingId === p.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Trash2 className="w-3.5 h-3.5" />}
                        </Button>
                      </div>
                    </div>
                    {conn && (
                      <div
                        className={[
                          "mx-4 mb-3 rounded-lg border px-3 py-2 text-[11px]",
                          conn.kind === "error"
                            ? "border-destructive/35 bg-destructive/10 text-destructive"
                            : conn.result.ok
                              ? "border-emerald-500/35 bg-emerald-500/10 text-foreground"
                              : "border-amber-500/35 bg-amber-500/10 text-foreground",
                        ].join(" ")}
                      >
                        {conn.kind === "error"
                          ? conn.message
                          : `${conn.result.message}${conn.result.latency_ms != null ? `（${conn.result.latency_ms}ms）` : ""}`}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <Dialog open={editOpen} onOpenChange={setEditOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>编辑供应商</DialogTitle></DialogHeader>
          {editTarget && (
            <div className="space-y-4 pt-2">
              <div className="text-[11px] text-muted-foreground font-mono">{editTarget.provider_code}</div>
              <Input
                placeholder="显示名称"
                value={editForm.display_name}
                onChange={(e) => setEditForm((f) => ({ ...f, display_name: e.target.value }))}
              />
              <Select value={editForm.transport_kind} onValueChange={applyEditTransportPreset}>
                <SelectTrigger><SelectValue placeholder="Transport" /></SelectTrigger>
                <SelectContent>
                  {PROVIDER_TRANSPORT_OPTIONS.map((item) => (
                    <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Select value={editForm.endpoint_type} onValueChange={(v) => setEditForm((f) => ({ ...f, endpoint_type: v }))}>
                <SelectTrigger><SelectValue placeholder="Endpoint Type" /></SelectTrigger>
                <SelectContent>
                  {PROVIDER_ENDPOINT_OPTIONS.map((item) => (
                    <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Input
                placeholder="Base URL"
                value={editForm.base_url}
                onChange={(e) => setEditForm((f) => ({ ...f, base_url: e.target.value }))}
              />
              <Input
                placeholder="新的 API Key（留空保持不变）"
                type="password"
                autoComplete="off"
                value={editForm.api_key}
                onChange={(e) => setEditForm((f) => ({ ...f, api_key: e.target.value }))}
              />
              <Button onClick={() => { void saveEdit(); }} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">
                保存
              </Button>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function ModelEndpointFields({
  model,
  onSaved,
  disabled,
}: {
  model: LLMModelItem;
  onSaved: () => Promise<void>;
  disabled?: boolean;
}) {
  const [base, setBase] = useState(model.base_url ?? "");
  const [key, setKey] = useState("");

  const save = async () => {
    const p: { base_url: string | null; api_key?: string | null } = {
      base_url: base.trim() || null,
    };
    if (key.trim()) p.api_key = key.trim();
    await api.updateModel(model.id, p);
    setKey("");
    await onSaved();
  };

  const clearKeyOverride = async () => {
    await api.updateModel(model.id, { api_key: null });
    await onSaved();
  };

  return (
    <div className="rounded-lg border border-border/60 bg-muted/20 px-3 py-2.5 space-y-2">
      <div className="text-[11px] font-medium text-muted-foreground">独立接入点（可选，默认继承供应商）</div>
      <div className="flex flex-col sm:flex-row gap-2">
        <Input
          className="text-xs font-mono h-8"
          placeholder="Base URL 覆盖"
          value={base}
          disabled={disabled}
          onChange={(e) => setBase(e.target.value)}
        />
        <Input
          className="text-xs h-8"
          type="password"
          autoComplete="off"
          placeholder="API Key 覆盖（留空不变）"
          value={key}
          disabled={disabled}
          onChange={(e) => setKey(e.target.value)}
        />
      </div>
      {model.api_key_masked && (
        <div className="text-[10px] text-muted-foreground font-mono">当前 Key：{model.api_key_masked}</div>
      )}
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="secondary" className="h-7 text-xs" disabled={disabled} onClick={() => { void save(); }}>
          保存接入点
        </Button>
        <Button size="sm" variant="ghost" className="h-7 text-xs" disabled={disabled} onClick={() => { void clearKeyOverride(); }}>
          使用供应商 Key
        </Button>
      </div>
    </div>
  );
}

function ModelSection({
  providers,
  models,
  onRefresh,
}: {
  providers: LLMProviderItem[];
  models: LLMModelItem[];
  onRefresh: () => Promise<void>;
}) {
  const [testingId, setTestingId] = useState<string | null>(null);
  const [connectivity, setConnectivity] = useState<Record<string, ModelConnectivityUi>>({});
  const [providerFilter, setProviderFilter] = useState<string>("__all__");
  const [selectedModelIds, setSelectedModelIds] = useState<string[]>([]);
  const [batchDeleting, setBatchDeleting] = useState(false);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    provider_id: "",
    model_code: "",
    display_name: "",
    model_family: "",
    context_window: "",
    base_url: "",
    api_key: "",
    enabled: true,
  });

  useEffect(() => {
    if (providerFilter !== "__all__") {
      setForm((p) => ({ ...p, provider_id: providerFilter }));
    } else if (providers.length > 0 && !form.provider_id) {
      // 默认用第一个供应商，方便快速建模
      setForm((p) => ({ ...p, provider_id: providers[0]?.id ?? "" }));
    }
  }, [providerFilter, providers]); // eslint-disable-line react-hooks/exhaustive-deps

  const filteredModels = useMemo(() => {
    if (providerFilter === "__all__") return models;
    return models.filter((m) => m.provider_id === providerFilter);
  }, [models, providerFilter]);

  useEffect(() => {
    const visible = new Set(filteredModels.map((m) => m.id));
    setSelectedModelIds((prev) => prev.filter((id) => visible.has(id)));
  }, [filteredModels]);

  const allVisibleSelected = filteredModels.length > 0 && filteredModels.every((m) => selectedModelIds.includes(m.id));

  const toggleSelectVisible = (checked: boolean) => {
    if (checked) {
      setSelectedModelIds(filteredModels.map((m) => m.id));
    } else {
      setSelectedModelIds([]);
    }
  };

  const toggleSelectOne = (modelId: string, checked: boolean) => {
    setSelectedModelIds((prev) => {
      if (checked) return Array.from(new Set([...prev, modelId]));
      return prev.filter((id) => id !== modelId);
    });
  };

  const handleCreate = async () => {
    if (!form.provider_id || !form.model_code || !form.display_name) return;
    await api.createModel({
      provider_id: form.provider_id || undefined,
      model_code: form.model_code.trim(),
      display_name: form.display_name.trim(),
      model_family: form.model_family.trim() || undefined,
      context_window: form.context_window ? Number(form.context_window) : undefined,
      base_url: form.base_url.trim() || undefined,
      api_key: form.api_key.trim() || undefined,
      enabled: form.enabled,
    });
    setOpen(false);
    setForm({
      provider_id: providerFilter !== "__all__" ? providerFilter : "",
      model_code: "",
      display_name: "",
      model_family: "",
      context_window: "",
      base_url: "",
      api_key: "",
      enabled: true,
    });
    onRefresh();
  };

  const handleBatchDelete = async () => {
    if (selectedModelIds.length === 0) return;
    const ok = await confirmDialog({
      title: `确认批量删除 ${selectedModelIds.length} 个模型？`,
      description: "影响所有引用这些模型的路由规则与已配置的项目任务。",
      danger: true,
      confirmText: `确认删除 ${selectedModelIds.length} 个`,
      requireText: selectedModelIds.length >= 5 ? "DELETE" : undefined,
    });
    if (!ok) return;
    setBatchDeleting(true);
    try {
      for (const modelId of selectedModelIds) {
        await api.deleteModel(modelId);
      }
      setSelectedModelIds([]);
      setConnectivity((prev) => {
        const next = { ...prev };
        for (const modelId of selectedModelIds) delete next[modelId];
        return next;
      });
      await onRefresh();
    } finally {
      setBatchDeleting(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="text-sm font-semibold">模型</div>
          <Select value={providerFilter} onValueChange={(v) => setProviderFilter(v)}>
            <SelectTrigger className="w-[220px]">
              <SelectValue placeholder="选择供应商" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__all__">全部供应商</SelectItem>
              {providers.map((p) => (
                <SelectItem key={p.id} value={p.id}>
                  {p.display_name}（{p.provider_code}）
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {filteredModels.length > 0 && (
            <label className="text-xs text-muted-foreground inline-flex items-center gap-1.5 ml-1">
              <input
                type="checkbox"
                checked={allVisibleSelected}
                onChange={(e) => toggleSelectVisible(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-border bg-background"
              />
              全选当前筛选
            </label>
          )}
        </div>

        <div className="flex justify-end gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={selectedModelIds.length === 0 || batchDeleting}
            onClick={() => { void handleBatchDelete(); }}
          >
            {batchDeleting ? <Loader2 className="w-4 h-4 mr-1.5 animate-spin" /> : <Trash2 className="w-4 h-4 mr-1.5" />}
            批量删除{selectedModelIds.length > 0 ? `（${selectedModelIds.length}）` : ""}
          </Button>
          <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700 text-white" onClick={() => setOpen(true)}>
            <Plus className="w-4 h-4 mr-1.5" /> 添加模型
          </Button>
        </div>
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>添加 LLM 模型</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 pt-2">
            <Select value={form.provider_id} onValueChange={(v) => setForm((p) => ({ ...p, provider_id: v }))}>
              <SelectTrigger>
                <SelectValue placeholder="选择供应商" />
              </SelectTrigger>
              <SelectContent>
                {providers.map((p) => (
                  <SelectItem key={p.id} value={p.id}>
                    {p.display_name}（{p.provider_code}）
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Input
              placeholder="Model Code（供应商真实模型ID，如 deepseek-chat / gpt-4o / claude-3-5-sonnet）"
              value={form.model_code}
              onChange={(e) => setForm((p) => ({ ...p, model_code: e.target.value }))}
            />
            <Input
              placeholder="显示名称（给人看的名字）"
              value={form.display_name}
              onChange={(e) => setForm((p) => ({ ...p, display_name: e.target.value }))}
            />
            <Input placeholder="Model Family（可选）" value={form.model_family} onChange={(e) => setForm((p) => ({ ...p, model_family: e.target.value }))} />
            <Input placeholder="Context Window（token，可选，如 8192）" value={form.context_window} onChange={(e) => setForm((p) => ({ ...p, context_window: e.target.value }))} />
            <Input
              placeholder="独立 Base URL（可选，默认同供应商，聚合网关/豆包可每模型不同）"
              value={form.base_url}
              onChange={(e) => setForm((p) => ({ ...p, base_url: e.target.value }))}
            />
            <Input
              type="password"
              autoComplete="off"
              placeholder="独立 API Key（可选，默认继承供应商）"
              value={form.api_key}
              onChange={(e) => setForm((p) => ({ ...p, api_key: e.target.value }))}
            />

            <div className="flex items-center justify-between gap-3">
              <div className="text-sm text-muted-foreground">启用</div>
              <Switch checked={form.enabled} onCheckedChange={(v) => setForm((p) => ({ ...p, enabled: v }))} />
            </div>

            <Button
              onClick={handleCreate}
              disabled={!form.provider_id || !form.model_code.trim() || !form.display_name.trim()}
              className="w-full bg-emerald-600 hover:bg-emerald-700 text-white"
            >
              创建
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {filteredModels.length > 0 ? (
        <div className="space-y-3">
          {filteredModels.map((m) => {
            const conn = connectivity[m.id];
            const prov = m.provider_id ? providers.find((p) => p.id === m.provider_id) : null;
            const parentOff = prov != null && !prov.enabled;
            return (
            <Card key={m.id}>
              <CardContent className="p-4 space-y-3">
                <div className="flex items-center gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <input
                        type="checkbox"
                        checked={selectedModelIds.includes(m.id)}
                        onChange={(e) => toggleSelectOne(m.id, e.target.checked)}
                        className="h-3.5 w-3.5 rounded border-border bg-background"
                        title="加入批量删除"
                      />
                      <span className="font-medium">{formatModelLabel(m)}</span>
                      <Badge variant="outline" className="text-[10px] font-mono">{m.model_code}</Badge>
                      {m.model_family && <Badge variant="secondary" className="text-[10px]">{m.model_family}</Badge>}
                      {m.context_window && <span className="text-[10px] text-muted-foreground font-mono">{(m.context_window / 1000).toFixed(0)}k ctx</span>}
                    </div>
                    <div className="text-[10px] text-muted-foreground font-mono">{formatDate(m.updated_at)}</div>
                  </div>

                  <div className="flex items-center gap-2 flex-wrap justify-end">
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-8"
                      disabled={testingId === m.id || parentOff}
                      onClick={() => {
                        void (async () => {
                          setTestingId(m.id);
                          try {
                            const r = await api.testModelConnectivity(m.id);
                            setConnectivity((prev) => ({
                              ...prev,
                              [m.id]: { kind: "result", result: r, at: Date.now() },
                            }));
                          } catch (e) {
                            setConnectivity((prev) => ({
                              ...prev,
                              [m.id]: { kind: "error", message: formatApiError(e), at: Date.now() },
                            }));
                          } finally {
                            setTestingId(null);
                          }
                        })();
                      }}
                    >
                      {testingId === m.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Cable className="w-3.5 h-3.5 mr-1" />}
                      连通测试
                    </Button>
                    <div className="hidden sm:block">
                      <Badge variant={m.enabled ? "default" : "secondary"} className="text-[10px]">
                        {m.enabled ? "启用" : "禁用"}
                      </Badge>
                    </div>
                    <Switch
                      checked={m.enabled}
                      disabled={parentOff}
                      onCheckedChange={async (v) => {
                        try {
                          await api.updateModel(m.id, { enabled: v });
                          onRefresh();
                        } catch (e) {
                          toastApiError(e, "切换模型状态失败");
                        }
                      }}
                    />
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-muted-foreground hover:text-destructive"
                      onClick={async () => {
                        await api.deleteModel(m.id);
                        setConnectivity((prev) => {
                          const next = { ...prev };
                          delete next[m.id];
                          return next;
                        });
                        setSelectedModelIds((prev) => prev.filter((id) => id !== m.id));
                        await onRefresh();
                      }}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>

                <ModelEndpointFields key={`${m.id}:${m.updated_at}`} model={m} onSaved={onRefresh} disabled={parentOff} />

                {conn && (
                  <div
                    className={[
                      "rounded-lg border px-3 py-2.5 text-xs space-y-1",
                      conn.kind === "error"
                        ? "border-destructive/40 bg-destructive/10 text-destructive"
                        : conn.result.ok
                          ? "border-emerald-500/35 bg-emerald-500/10 text-foreground"
                          : "border-amber-500/40 bg-amber-500/10 text-foreground",
                    ].join(" ")}
                  >
                    {conn.kind === "error" ? (
                      <>
                        <div className="font-semibold">请求失败</div>
                        <div className="text-[11px] whitespace-pre-wrap break-words font-mono opacity-90">{conn.message}</div>
                      </>
                    ) : (
                      <>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold">{conn.result.ok ? "连通成功" : "调用失败"}</span>
                          {conn.result.latency_ms != null && (
                            <Badge variant="outline" className="text-[10px] font-mono">
                              {conn.result.latency_ms} ms
                            </Badge>
                          )}
                          {conn.result.provider_code && (
                            <span className="text-[10px] text-muted-foreground font-mono">
                              {conn.result.provider_code} / {conn.result.model_code}
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-muted-foreground whitespace-pre-wrap break-words">
                          {conn.result.message}
                        </div>
                      </>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
            );
          })}
        </div>
      ) : (
        <p className="text-center text-muted-foreground py-10">暂无模型</p>
      )}
    </div>
  );
}

function PolicySection({
  providers,
  models,
  policies,
  candidates,
  onRefresh,
  variant = "workflow",
}: {
  providers: LLMProviderItem[];
  models: LLMModelItem[];
  policies: LLMRoutingPolicyItem[];
  candidates: LLMRoutingCandidateItem[];
  onRefresh: () => Promise<void>;
  variant?: "workflow" | "registry";
}) {
  const INHERIT_VALUE = "__inherit__";
  const DENY_VALUE = "__deny__";

  const safe = (s: string) => s.toLowerCase().replace(/[^a-z0-9_]+/g, "_").slice(0, 60);

  const providerById = useMemo(() => new Map(providers.map((p) => [p.id, p])), [providers]);
  const allModelById = useMemo(() => new Map(models.map((m) => [m.id, m])), [models]);
  const enabledProviders = useMemo(() => providers.filter((p) => p.enabled), [providers]);

  const enabledProviderIds = useMemo(() => new Set(enabledProviders.map((p) => p.id)), [enabledProviders]);
  // 若供应商被删除/禁用，则它下面的模型也不应出现在下拉选择中
  const enabledModels = useMemo(
    () =>
      models.filter((m) => {
        if (!m.enabled) return false;
        if (!m.provider_id) return true;
        return enabledProviderIds.has(m.provider_id);
      }),
    [models, enabledProviderIds],
  );
  const modelById = useMemo(() => new Map(enabledModels.map((m) => [m.id, m])), [enabledModels]);

  // 全局路由（project_id=null）
  const globalPolicies = useMemo(() => policies.filter((p) => p.project_id === null), [policies]);
  const policyIndex = useMemo(() => {
    const map = new Map<string, LLMRoutingPolicyItem>();
    for (const p of globalPolicies) map.set(`${p.task_type}||${p.mode}`, p);
    return map;
  }, [globalPolicies]);

  const taskTypes = useMemo(() => {
    const s = new Set<string>(ALL_MAIN_TASK_TYPES);
    for (const p of globalPolicies) s.add(p.task_type);
    return Array.from(s).sort((a, b) => a.localeCompare(b));
  }, [globalPolicies]);

  const taskLabel = (tt: string) => {
    const m: Record<string, string> = {
      report_chat: "报告问答（report_chat）",
      report_builder: "报告生成（report_builder）",
      dialogue: "多角色对话（dialogue）",
      agent_init: "Agent 初始化（agent_init）",
      simulation_decision: "仿真 · 决策（simulation_decision）",
      simulation_plan: "仿真 · 计划（simulation_plan）",
      simulation_reflection: "仿真 · 反思（simulation_reflection）",
      graph_judge: "图谱判断（graph_judge）",
      extract: "图谱抽取（extract）",
    };
    return m[tt] ?? tt;
  };

  const parseVersion = (modelCode: string) => {
    const m = modelCode.match(/(?:^|[-_/])v(\d+(?:\.\d+)*)/i) || modelCode.match(/(?:^|[-_/])v(\d+)/i);
    if (m?.[1]) return `v${m[1]}`;
    return null;
  };

  const hueFromString = (s: string) => {
    let h = 0;
    for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) % 360;
    return h;
  };

  const [draft, setDraft] = useState<Record<string, Record<string, string>>>({});
  const [previewTask, setPreviewTask] = useState<string>("extract");
  const [previewMode, setPreviewMode] = useState<string>("balanced");
  const [previewLoading, setPreviewLoading] = useState(false);
  const [preview, setPreview] = useState<LLMResolvePreviewResponse | null>(null);
  const [candidateOpen, setCandidateOpen] = useState(false);
  const [candidateForm, setCandidateForm] = useState({
    policy_id: "",
    order_no: "2",
    provider_id: "__inherit__",
    model_id: "__inherit__",
    timeout_seconds: "",
    max_retries: "",
  });

  const selectionFromPolicy = (existing: LLMRoutingPolicyItem | undefined): string => {
    if (!existing || !existing.enabled) return INHERIT_VALUE;
    const actionType = String(existing.action_type || (existing.config_json || {}).action_type || "route").toLowerCase();
    if (actionType === "inherit") return INHERIT_VALUE;
    if (actionType === "deny") return DENY_VALUE;
    if (existing.model_id) return `m:${existing.model_id}`;
    if (existing.provider_id) return `p:${existing.provider_id}`;
    return INHERIT_VALUE;
  };

  const candidatesByPolicy = useMemo(() => {
    const map = new Map<string, LLMRoutingCandidateItem[]>();
    for (const c of candidates) {
      const arr = map.get(c.policy_id) ?? [];
      arr.push(c);
      map.set(c.policy_id, arr);
    }
    for (const [key, arr] of map.entries()) {
      arr.sort((a, b) => (a.order_no - b.order_no) || a.created_at.localeCompare(b.created_at));
      map.set(key, arr);
    }
    return map;
  }, [candidates]);

  useEffect(() => {
    const next: Record<string, Record<string, string>> = {};
    for (const tt of taskTypes) {
      next[tt] = {};
      for (const preset of ROUTING_MODE_PRESETS) {
        next[tt][preset.mode] = selectionFromPolicy(policyIndex.get(`${tt}||${preset.mode}`));
      }
    }
    setDraft(next);
  }, [taskTypes, policyIndex]);

  const dirtyCount = useMemo(() => {
    let count = 0;
    for (const tt of taskTypes) {
      for (const preset of ROUTING_MODE_PRESETS) {
        const key = `${tt}||${preset.mode}`;
        const saved = selectionFromPolicy(policyIndex.get(key));
        const current = draft[tt]?.[preset.mode] ?? INHERIT_VALUE;
        if (saved !== current) count += 1;
      }
    }
    return count;
  }, [taskTypes, draft, policyIndex]);

  useEffect(() => {
    if (taskTypes.length === 0) return;
    if (!taskTypes.includes(previewTask)) {
      setPreviewTask(taskTypes[0]);
    }
  }, [taskTypes, previewTask]);

  const loadPreview = async (taskType: string, mode: string) => {
    if (!taskType) return;
    setPreviewLoading(true);
    try {
      const data = await api.resolveRoutePreview({ task_type: taskType, mode });
      setPreview(data);
    } catch (e) {
      setPreview(null);
      console.error(e);
    } finally {
      setPreviewLoading(false);
    }
  };

  useEffect(() => {
    void loadPreview(previewTask, previewMode);
  }, [previewTask, previewMode, policies, candidates]);

  const openCandidateDialog = (policyId: string) => {
    const existing = candidatesByPolicy.get(policyId) ?? [];
    const nextOrder = existing.length > 0 ? Math.max(...existing.map((x) => x.order_no)) + 1 : 2;
    setCandidateForm({
      policy_id: policyId,
      order_no: String(nextOrder),
      provider_id: "__inherit__",
      model_id: "__inherit__",
      timeout_seconds: "",
      max_retries: "",
    });
    setCandidateOpen(true);
  };

  const submitCandidate = async () => {
    const orderNo = Number(candidateForm.order_no);
    if (!candidateForm.policy_id || !Number.isFinite(orderNo) || orderNo < 1) return;
    const config_json: Record<string, unknown> = {};
    if (candidateForm.timeout_seconds.trim()) {
      const t = Number(candidateForm.timeout_seconds.trim());
      if (Number.isFinite(t) && t > 0) config_json.timeout_seconds = Math.floor(t);
    }
    if (candidateForm.max_retries.trim()) {
      const r = Number(candidateForm.max_retries.trim());
      if (Number.isFinite(r) && r >= 0) config_json.max_retries = Math.floor(r);
    }
    await api.createRoutingCandidate({
      policy_id: candidateForm.policy_id,
      order_no: Math.floor(orderNo),
      provider_id: candidateForm.provider_id === "__inherit__" ? null : candidateForm.provider_id,
      model_id: candidateForm.model_id === "__inherit__" ? null : candidateForm.model_id,
      enabled: true,
      config_json,
    });
    setCandidateOpen(false);
    await onRefresh();
  };

  const handleSaveAll = async () => {
    for (const tt of taskTypes) {
      for (const preset of ROUTING_MODE_PRESETS) {
        const selected = draft[tt]?.[preset.mode] ?? INHERIT_VALUE;
        const key = `${tt}||${preset.mode}`;
        const existing = policyIndex.get(key);
        const priority = existing?.priority ?? 1000;
        const name = `Basic: ${taskLabel(tt)} / ${preset.label}`;

        if (selected === INHERIT_VALUE) {
          if (existing) {
            await api.updateRoutingPolicy(existing.id, {
              enabled: true,
              action_type: "inherit",
              provider_id: null,
              model_id: null,
              priority,
              name,
              config_json: { ...(existing.config_json || {}), action_type: "inherit" },
            });
          } else {
            await api.createRoutingPolicy({
              policy_code: `inherit_${safe(tt)}_${safe(preset.mode)}`,
              name,
              task_type: tt,
              mode: preset.mode,
              provider_id: null,
              model_id: null,
              enabled: true,
              priority,
              project_id: null,
              action_type: "inherit",
              config_json: { action_type: "inherit" },
            });
          }
          continue;
        }

        if (selected === DENY_VALUE) {
          if (existing) {
            await api.updateRoutingPolicy(existing.id, {
              provider_id: null,
              model_id: null,
              enabled: true,
              priority,
              name,
              action_type: "deny",
              config_json: { ...(existing.config_json || {}), action_type: "deny" },
            });
          } else {
            await api.createRoutingPolicy({
              policy_code: `deny_${safe(tt)}_${safe(preset.mode)}`,
              name,
              task_type: tt,
              mode: preset.mode,
              provider_id: null,
              model_id: null,
              enabled: true,
              priority,
              project_id: null,
              action_type: "deny",
              config_json: { action_type: "deny" },
            });
          }
          continue;
        }

        if (selected.startsWith("m:")) {
          const modelId = selected.slice(2);
          const model = modelById.get(modelId);
          if (!model) continue;
          const provider_id = model.provider_id ?? null;
          const model_id = modelId;

          if (existing) {
            await api.updateRoutingPolicy(existing.id, {
              provider_id,
              model_id,
              enabled: true,
              priority,
              name,
              action_type: "route",
              config_json: { ...(existing.config_json || {}), action_type: "route" },
            });
          } else {
            await api.createRoutingPolicy({
              policy_code: `dify_${safe(tt)}_${safe(preset.mode)}`,
              name,
              task_type: tt,
              mode: preset.mode,
              provider_id,
              model_id,
              enabled: true,
              priority,
              project_id: null,
              action_type: "route",
              config_json: { action_type: "route" },
            });
          }
        } else if (selected.startsWith("p:")) {
          const providerId = selected.slice(2);
          const provider = providerById.get(providerId);
          if (!provider) continue;

          if (existing) {
            await api.updateRoutingPolicy(existing.id, {
              provider_id: providerId,
              model_id: null,
              enabled: true,
              priority,
              name,
              action_type: "route",
              config_json: { ...(existing.config_json || {}), action_type: "route" },
            });
          } else {
            await api.createRoutingPolicy({
              policy_code: `dify_${safe(tt)}_${safe(preset.mode)}`,
              name,
              task_type: tt,
              mode: preset.mode,
              provider_id: providerId,
              model_id: null,
              enabled: true,
              priority,
              project_id: null,
              action_type: "route",
              config_json: { action_type: "route" },
            });
          }
        }
      }
    }
    await onRefresh();
  };

  const renderModeCell = (tt: string, preset: (typeof ROUTING_MODE_PRESETS)[number]) => {
    const value = draft[tt]?.[preset.mode] ?? INHERIT_VALUE;
    return (
      <Select
        key={`${tt}-${preset.mode}`}
        value={value}
        onValueChange={(v) => {
          setDraft((prev) => ({
            ...prev,
            [tt]: { ...(prev[tt] ?? {}), [preset.mode]: v },
          }));
        }}
      >
        <SelectTrigger className="h-9">
          <SelectValue placeholder="选择" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={INHERIT_VALUE}>继承默认（不在此处指定）</SelectItem>
          <SelectItem value={DENY_VALUE}>硬禁用（拒绝调用）</SelectItem>
          {enabledProviders.map((p) => (
            <SelectItem key={`p:${p.id}`} value={`p:${p.id}`}>
              <div className="flex items-center gap-2 min-w-0">
                <span
                  className="w-2.5 h-2.5 rounded-full shrink-0"
                  style={{ backgroundColor: `hsl(${hueFromString(p.provider_code)} 85% 55%)` }}
                />
                <div className="min-w-0">
                  <div className="text-[11px] font-medium truncate">{p.display_name}</div>
                  <div className="text-[10px] text-muted-foreground font-mono truncate">provider 默认模型</div>
                </div>
              </div>
            </SelectItem>
          ))}
          {enabledModels.map((m) => {
            const provider = m.provider_id ? providerById.get(m.provider_id) ?? null : null;
            const hue = hueFromString(provider?.provider_code ?? m.id);
            const ver = parseVersion(m.model_code);
            const ctx = m.context_window ? `${(m.context_window / 1000).toFixed(0)}k` : "";
            return (
              <SelectItem key={`m:${m.id}`} value={`m:${m.id}`}>
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="w-2.5 h-2.5 rounded-full shrink-0"
                    style={{ backgroundColor: `hsl(${hue} 85% 55%)` }}
                  />
                  <div className="min-w-0">
                    <div className="text-[11px] font-medium truncate">
                      {provider?.display_name ? `${provider.display_name} · ` : ""}
                      {formatModelLabel(m)}
                    </div>
                    <div className="text-[10px] text-muted-foreground font-mono truncate">
                      {m.model_code} {ver ? ver : ""} {ctx ? `· ${ctx}` : ""}
                    </div>
                  </div>
                </div>
              </SelectItem>
            );
          })}
        </SelectContent>
      </Select>
    );
  };

  const previewCandidates = (preview?.candidates ?? []) as Array<Record<string, unknown>>;
  const previewSelectedPolicy = (preview?.selected_policy ?? null) as Record<string, unknown> | null;

  if (variant === "registry") {
    return (
      <div className="space-y-3">
        <p className="text-sm text-muted-foreground leading-relaxed">
          以下为数据库中的全局策略行（<span className="font-mono">project_id</span> 为空）。可删除冗余项或核对{" "}
          <span className="font-mono">policy_code</span>
          ；日常调整请优先在「主流程路由」按业务块编辑。此处支持维护候选链（按 order_no 顺序回退）。
        </p>

        <Dialog open={candidateOpen} onOpenChange={setCandidateOpen}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>添加候选路由</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 pt-2">
              <Input
                placeholder="order_no（建议从 2 开始）"
                value={candidateForm.order_no}
                onChange={(e) => setCandidateForm((p) => ({ ...p, order_no: e.target.value }))}
              />
              <Select
                value={candidateForm.provider_id}
                onValueChange={(v) => setCandidateForm((p) => ({ ...p, provider_id: v }))}
              >
                <SelectTrigger>
                  <SelectValue placeholder="供应商（可选，留空则继承策略）" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="__inherit__">继承策略供应商</SelectItem>
                  {providers.map((p) => (
                    <SelectItem key={p.id} value={p.id}>
                      {p.display_name}（{p.provider_code}）
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Select
                value={candidateForm.model_id}
                onValueChange={(v) => setCandidateForm((p) => ({ ...p, model_id: v }))}
              >
                <SelectTrigger>
                  <SelectValue placeholder="模型（可选，留空则继承策略）" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="__inherit__">继承策略模型</SelectItem>
                  {models.map((m) => (
                    <SelectItem key={m.id} value={m.id}>
                      {formatModelLabel(m)}（{m.model_code}）
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Input
                placeholder="timeout_seconds（可选）"
                value={candidateForm.timeout_seconds}
                onChange={(e) => setCandidateForm((p) => ({ ...p, timeout_seconds: e.target.value }))}
              />
              <Input
                placeholder="max_retries（可选）"
                value={candidateForm.max_retries}
                onChange={(e) => setCandidateForm((p) => ({ ...p, max_retries: e.target.value }))}
              />
              <Button onClick={() => void submitCandidate()} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">
                创建候选
              </Button>
            </div>
          </DialogContent>
        </Dialog>

        {globalPolicies.length === 0 ? (
          <p className="text-center text-muted-foreground py-12 text-sm">暂无全局策略记录</p>
        ) : (
          <div className="space-y-2">
            {globalPolicies.map((p) => {
              const rows = candidatesByPolicy.get(p.id) ?? [];
              return (
              <Card key={p.id}>
                <CardContent className="p-3 space-y-3">
                  <div className="flex items-start gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium truncate">{p.name}</div>
                      <div className="text-[11px] text-muted-foreground font-mono mt-1">
                        {p.task_type} · {p.mode} · {p.policy_code} · action={p.action_type}
                        {!p.enabled && " · 已禁用"}
                      </div>
                    </div>
                    <div className="flex items-center gap-1">
                      <Button variant="outline" size="sm" className="h-8" onClick={() => openCandidateDialog(p.id)}>
                        添加候选
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 text-muted-foreground hover:text-destructive"
                        onClick={async () => {
                          await api.deleteRoutingPolicy(p.id);
                          await onRefresh();
                        }}
                      >
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  </div>

                  {rows.length > 0 ? (
                    <div className="space-y-1.5 rounded-lg border border-border/70 bg-muted/20 p-2">
                      {rows.map((c) => {
                        const model = c.model_id ? (allModelById.get(c.model_id) ?? null) : null;
                        const providerFromModel = model?.provider_id ? (providerById.get(model.provider_id) ?? null) : null;
                        const provider = c.provider_id ? (providerById.get(c.provider_id) ?? null) : providerFromModel;
                        const timeout = Number((c.config_json || {}).timeout_seconds || 0);
                        const retries = Number((c.config_json || {}).max_retries || 0);
                        return (
                          <div key={c.id} className="flex items-center gap-2 rounded-md bg-background/60 px-2 py-1.5 text-[11px]">
                            <Badge variant="outline" className="font-mono">#{c.order_no}</Badge>
                            <span className="min-w-0 flex-1 truncate">
                              {(provider?.display_name || provider?.provider_code || "继承供应商")} · {model ? formatModelLabel(model) : "继承模型"}
                            </span>
                            {(timeout > 0 || retries > 0) && (
                              <span className="font-mono text-muted-foreground">
                                {timeout > 0 ? `t=${timeout}s` : ""} {retries > 0 ? `r=${retries}` : ""}
                              </span>
                            )}
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-6 w-6 text-muted-foreground hover:text-destructive"
                              onClick={async () => {
                                await api.deleteRoutingCandidate(c.id);
                                await onRefresh();
                              }}
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </Button>
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="text-[11px] text-muted-foreground rounded-lg border border-dashed border-border/70 px-2 py-2">
                      无候选链，默认只使用策略本身的 provider/model。
                    </div>
                  )}
                </CardContent>
              </Card>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  const gridCols = "minmax(200px,1.1fr) repeat(4, minmax(0, 1fr))";

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
        <div>
          <div className="text-sm font-semibold">主流程路由</div>
          <div className="text-xs text-muted-foreground mt-0.5 max-w-2xl leading-relaxed">
            按业务块主次展示：每行任务在 Fast / Long context / Balanced / Default 四种模式下可分别选择「继承默认」「硬禁用」「走供应商默认」或「指定模型」。
            继承默认表示：当前任务/模式不强制指定，继续回退匹配同任务其他模式、`default` 任务或环境兜底。
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {dirtyCount > 0 && (
            <Badge variant="outline" className="text-[11px]">
              未保存 {dirtyCount} 项
            </Badge>
          )}
          <Button
            className="bg-emerald-600 hover:bg-emerald-700 text-white"
            onClick={() => { void handleSaveAll(); }}
            disabled={enabledProviders.length === 0 && enabledModels.length === 0}
          >
            保存全部
          </Button>
        </div>
      </div>

      {enabledProviders.length === 0 && enabledModels.length === 0 && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-500/25 bg-amber-500/10 p-3 text-sm text-amber-900 dark:text-amber-200">
          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
          <div>当前没有可用的供应商或模型。请先在「供应商与模型」页添加并启用后再配置路由。</div>
        </div>
      )}

      <Card className="border-border/80">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">路由解析预览</CardTitle>
          <CardDescription className="text-xs">
            用真实解析器预览最终命中策略和候选链。预览只基于“已保存配置”，草稿改动需先点击“保存全部”。
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <Select value={previewTask} onValueChange={setPreviewTask}>
              <SelectTrigger className="w-[240px]">
                <SelectValue placeholder="任务类型" />
              </SelectTrigger>
              <SelectContent>
                {taskTypes.map((tt) => (
                  <SelectItem key={tt} value={tt}>
                    {taskLabel(tt)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select value={previewMode} onValueChange={setPreviewMode}>
              <SelectTrigger className="w-[160px]">
                <SelectValue placeholder="模式" />
              </SelectTrigger>
              <SelectContent>
                {ROUTING_MODE_PRESETS.map((pr) => (
                  <SelectItem key={pr.mode} value={pr.mode}>{pr.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button
              variant="outline"
              size="sm"
              className="h-9"
              disabled={previewLoading}
              onClick={() => { void loadPreview(previewTask, previewMode); }}
            >
              {previewLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : "刷新预览"}
            </Button>
          </div>

          {preview ? (
            <div className="space-y-2 text-xs">
              {dirtyCount > 0 && (
                <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-amber-900 dark:text-amber-200">
                  当前有 {dirtyCount} 项未保存，预览结果可能与下方草稿不一致。
                </div>
              )}
              <div className="rounded-lg border border-border/70 bg-muted/20 px-3 py-2">
                <span className="text-muted-foreground">选中策略：</span>
                <span className="font-mono ml-1">{String(previewSelectedPolicy?.policy_code || "无（走环境兜底）")}</span>
                <span className="ml-2 text-muted-foreground">action=</span>
                <Badge variant="outline" className="ml-1 font-mono">{String(preview.action_type)}</Badge>
              </div>
              {previewSelectedPolicy && String(previewSelectedPolicy.mode || "") !== String(preview.mode || "") && (
                <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-2 text-amber-900 dark:text-amber-200">
                  当前模式 `{preview.mode}` 未直接命中，已回退到策略模式 `{String(previewSelectedPolicy.mode || "-")}`。
                </div>
              )}

              {Array.isArray(preview.matched_policies) && preview.matched_policies.length > 0 && (
                <div className="rounded-lg border border-border/70 bg-background/40 px-3 py-2">
                  <div className="text-[11px] text-muted-foreground mb-1">候选策略匹配顺序</div>
                  <div className="space-y-1">
                    {preview.matched_policies.slice(0, 5).map((item, idx) => {
                      const row = item as Record<string, unknown>;
                      return (
                        <div key={`${String(row.id || idx)}-${idx}`} className="font-mono text-[11px] text-muted-foreground">
                          #{idx + 1} {String(row.policy_code || "-")} · {String(row.task_type || "-")} / {String(row.mode || "-")} · action={String(row.action_type || "-")}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {previewCandidates.length > 0 ? (
                <div className="space-y-1">
                  {previewCandidates.map((c, idx) => (
                    <div key={`${String(c.candidate_id || idx)}-${idx}`} className="rounded-lg border border-border/70 px-3 py-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="secondary" className="font-mono text-[10px]">
                          #{String(c.order_no ?? idx + 1)}
                        </Badge>
                        <span className="font-mono text-[11px]">
                          {String(c.provider_code || "-")} / {String(c.model_code || "-")}
                        </span>
                        <span className="text-muted-foreground">source={String(c.source || "-")}</span>
                        <Badge variant={c.usable ? "default" : "outline"} className="text-[10px]">
                          {c.usable ? "usable" : "unusable"}
                        </Badge>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="rounded-lg border border-dashed border-border/70 px-3 py-2 text-muted-foreground">
                  当前无可用候选链（可能是 `deny` 动作，或模型/密钥缺失）。
                </div>
              )}
            </div>
          ) : (
            <div className="text-xs text-muted-foreground">暂无预览结果。</div>
          )}
        </CardContent>
      </Card>

      <div className="space-y-5">
        {FLOW_GROUPS.map((group) => {
          const rows = group.tasks.filter((tt) => taskTypes.includes(tt));
          if (rows.length === 0) return null;
          return (
            <Card key={group.id} className="overflow-hidden border-border/90 shadow-sm">
              <CardHeader className="py-4 bg-muted/40 border-b border-border/80">
                <CardTitle className="text-base">{group.title}</CardTitle>
                <CardDescription className="text-xs leading-relaxed">{group.subtitle}</CardDescription>
              </CardHeader>
              <CardContent className="pt-5 pb-5">
                <div className="grid gap-2 text-[11px] text-muted-foreground mb-3" style={{ gridTemplateColumns: gridCols }}>
                  <div>任务</div>
                  {ROUTING_MODE_PRESETS.map((pr) => (
                    <div key={pr.mode} className="hidden sm:block">
                      {pr.label}
                    </div>
                  ))}
                </div>
                <div className="space-y-4">
                  {rows.map((tt) => (
                    <div key={tt} className="space-y-2 sm:space-y-0">
                      <div className="text-xs text-foreground/90 font-medium sm:hidden border-b border-border/60 pb-1">
                        {taskLabel(tt)}
                      </div>
                      <div className="grid gap-2 sm:gap-3 sm:items-center" style={{ gridTemplateColumns: gridCols }}>
                        <div className="text-xs text-muted-foreground break-words leading-snug hidden sm:block">
                          {taskLabel(tt)}
                        </div>
                        {ROUTING_MODE_PRESETS.map((preset) => (
                          <div key={preset.mode} className="min-w-0">
                            <div className="text-[10px] text-muted-foreground mb-1 sm:hidden">{preset.label}</div>
                            {renderModeCell(tt, preset)}
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

function ConfigStatCard({
  icon: Icon,
  label,
  value,
  hint,
}: {
  icon: typeof Boxes;
  label: string;
  value: string;
  hint: string;
}) {
  return (
    <div className="group rounded-2xl border border-border/80 bg-card px-5 py-4 shadow-sm transition-all duration-200 hover:shadow-md hover:-translate-y-0.5">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1.5">
          <div className="text-[10px] uppercase tracking-wider text-muted-foreground font-medium">{label}</div>
          <div className="text-sm font-semibold text-foreground leading-snug">{value}</div>
        </div>
        <div className="rounded-xl bg-emerald-500/10 p-2 ring-1 ring-inset ring-emerald-500/20 transition-colors duration-200 group-hover:bg-emerald-500/15 group-hover:ring-emerald-500/30">
          <Icon className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
        </div>
      </div>
      <div className="mt-2 text-[11px] leading-relaxed text-muted-foreground">{hint}</div>
    </div>
  );
}

function formatModelLabel(m: LLMModelItem): string {
  const code = m.model_code ? String(m.model_code) : "";
  // 优先显示从上游拉取到的真实模型名，其次才用 display_name / code
  if (m.upstream_display_name) return String(m.upstream_display_name);
  if (m.display_name) return String(m.display_name);
  return code || "model";
}
