import { useEffect, useMemo, useState } from "react";
import { Plus, Loader2, Trash2, AlertTriangle, Pencil, Cable, Wifi, Boxes, Route, Globe2 } from "lucide-react";
import {
  api,
  type LLMProviderItem,
  type LLMModelItem,
  type LLMModelConnectivityResult,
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

export default function LLMConfigPage() {
  const [providers, setProviders] = useState<LLMProviderItem[]>([]);
  const [models, setModels] = useState<LLMModelItem[]>([]);
  const [policies, setPolicies] = useState<LLMRoutingPolicyItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const [p, m, r] = await Promise.all([api.listProviders(), api.listModels(), api.listRoutingPolicies()]);
      setProviders(p); setModels(m); setPolicies(r);
    } catch (e) { console.error(e); }
    setLoading(false);
  };

  useEffect(() => { load(); }, []);

  if (loading) return <div className="flex justify-center py-20"><Loader2 className="w-6 h-6 animate-spin text-emerald-500" /></div>;

  const enabledProviders = providers.filter((item) => item.enabled);
  const enabledModels = models.filter((item) => item.enabled);
  const globalPolicyCount = policies.filter((x) => x.project_id === null && x.enabled).length;

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <div className="mb-6 space-y-4">
        <div className="flex flex-col gap-2 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="text-xl font-semibold tracking-tight">LLM 与路由</h1>
            <p className="text-sm text-muted-foreground mt-1 max-w-3xl leading-relaxed">
              先按业务链路确定“谁负责什么”，再维护供应商、模型和行级策略。页面分成三个层面：主流程路由、模型栈、策略明细。
            </p>
          </div>
          <div className="rounded-2xl border border-border/80 bg-gradient-to-br from-emerald-500/10 via-background to-background px-4 py-3 text-xs text-muted-foreground">
            <div className="font-medium text-foreground">布局原则</div>
            <div className="mt-1 max-w-md leading-relaxed">
              先看流程分工，再看资源供给，最后才看底层策略行，减少在长表单里来回跳转。
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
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
      </div>

      <Tabs defaultValue="workflow">
        <TabsList className="mb-4 flex flex-wrap h-auto gap-1 justify-start">
          <TabsTrigger value="workflow" className="text-xs sm:text-sm">主流程路由</TabsTrigger>
          <TabsTrigger value="stack" className="text-xs sm:text-sm">
            供应商与模型
            <span className="ml-1 text-muted-foreground font-mono text-[10px]">{providers.length}/{models.length}</span>
          </TabsTrigger>
          <TabsTrigger value="registry" className="text-xs sm:text-sm">
            策略明细
            <span className="ml-1 text-muted-foreground font-mono text-[10px]">{policies.filter((x) => x.project_id === null).length}</span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="workflow">
          <PolicySection
            variant="workflow"
            providers={providers}
            models={models}
            policies={policies}
            onRefresh={load}
          />
        </TabsContent>

        <TabsContent value="stack" className="space-y-6">
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
            <div className="space-y-10">
              <section className="space-y-3">
                <div>
                  <h2 className="text-sm font-semibold text-foreground">供应商</h2>
                  <p className="text-xs text-muted-foreground mt-0.5">维护入口、密钥与启停状态，并可直接用该供应商下的启用模型做连通探测。</p>
                </div>
                <ProviderSection providers={providers} models={models} onRefresh={load} />
              </section>
              <section className="space-y-3">
                <div>
                  <h2 className="text-sm font-semibold text-foreground">模型</h2>
                  <p className="text-xs text-muted-foreground mt-0.5">模型归属于供应商，可补充模型族、上下文长度，并做单模型探活。</p>
                </div>
                <ModelSection providers={providers} models={models} onRefresh={load} />
              </section>
            </div>

            <aside className="space-y-4">
              <Card className="border-border/80">
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm">渲染策略</CardTitle>
                  <CardDescription className="text-xs leading-relaxed">
                    供应商卡片支持用网络图标提升识别度，但不会依赖外网才能正常工作。
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs text-muted-foreground leading-relaxed">
                  <div>优先：`simpleicons.org` CDN 图标。</div>
                  <div>回退：本地字母徽标与渐变底色。</div>
                  <div>处理：已加 `lazy loading` 与 `no-referrer`，降低页面噪声与外链暴露。</div>
                </CardContent>
              </Card>

              <Card className="border-border/80">
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm">推荐操作顺序</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2 text-xs text-muted-foreground leading-relaxed">
                  <div>1. 先启用供应商与模型，确认连通。</div>
                  <div>2. 再到“主流程路由”为图谱、角色、仿真、报告分配默认入口。</div>
                  <div>3. 只有出现特殊项目覆盖时，才回到“策略明细”核对行级记录。</div>
                </CardContent>
              </Card>
            </aside>
          </div>
        </TabsContent>

        <TabsContent value="registry">
          <PolicySection
            variant="registry"
            providers={providers}
            models={models}
            policies={policies}
            onRefresh={load}
          />
        </TabsContent>
      </Tabs>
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
  onRefresh: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<LLMProviderItem | null>(null);
  const [editForm, setEditForm] = useState({ display_name: "", base_url: "", api_key: "" });
  const [form, setForm] = useState({ provider_code: "", display_name: "", provider_kind: "openai_compatible", base_url: "", api_key: "" });
  const [probeByPid, setProbeByPid] = useState<Record<string, ModelConnectivityUi>>({});
  const [probingId, setProbingId] = useState<string | null>(null);

  const firstEnabledModel = (providerId: string) =>
    models.find((m) => m.provider_id === providerId && m.enabled);

  const probeProvider = (p: LLMProviderItem) => {
    const m = firstEnabledModel(p.id);
    if (!m) {
      setProbeByPid((prev) => ({
        ...prev,
        [p.id]: {
          kind: "error",
          message: "该供应商下没有已启用的模型：请先在下方「模型」中添加并启用后再测连通。",
          at: Date.now(),
        },
      }));
      return;
    }
    setProbingId(p.id);
    void (async () => {
      try {
        const r = await api.testModelConnectivity(m.id);
        setProbeByPid((prev) => ({ ...prev, [p.id]: { kind: "result", result: r, at: Date.now() } }));
      } catch (e) {
        setProbeByPid((prev) => ({ ...prev, [p.id]: { kind: "error", message: String(e), at: Date.now() } }));
      } finally {
        setProbingId(null);
      }
    })();
  };

  const handleCreate = async () => {
    if (!form.provider_code || !form.display_name) return;
    await api.createProvider(form);
    setOpen(false);
    setForm({ provider_code: "", display_name: "", provider_kind: "openai_compatible", base_url: "", api_key: "" });
    onRefresh();
  };

  const toggleEnabled = async (p: LLMProviderItem) => {
    await api.updateProvider(p.id, { enabled: !p.enabled });
    onRefresh();
  };

  const openEdit = (p: LLMProviderItem) => {
    setEditTarget(p);
    setEditForm({ display_name: p.display_name, base_url: p.base_url || "", api_key: "" });
    setEditOpen(true);
  };

  const saveEdit = async () => {
    if (!editTarget) return;
    try {
      const payload: {
        display_name: string;
        base_url: string | null;
        api_key?: string;
      } = {
        display_name: editForm.display_name.trim() || editTarget.display_name,
        base_url: editForm.base_url.trim() || null,
      };
      if (editForm.api_key.trim()) payload.api_key = editForm.api_key.trim();
      await api.updateProvider(editTarget.id, payload as Parameters<typeof api.updateProvider>[1]);
      setEditOpen(false);
      setEditTarget(null);
      onRefresh();
    } catch (e) {
      alert(String(e));
    }
  };

  return (
    <div>
      <div className="flex justify-end mb-3">
        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild>
            <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700 text-white">
              <Plus className="w-4 h-4 mr-1.5" /> 添加供应商
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader><DialogTitle>添加 LLM 供应商</DialogTitle></DialogHeader>
            <div className="space-y-4 pt-2">
              <Input placeholder="供应商编码" value={form.provider_code} onChange={(e) => setForm({ ...form, provider_code: e.target.value })} />
              <Input placeholder="显示名称" value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
              <Select value={form.provider_kind} onValueChange={(v) => setForm({ ...form, provider_kind: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="openai_compatible">OpenAI Compatible</SelectItem>
                  <SelectItem value="anthropic">Anthropic</SelectItem>
                  <SelectItem value="custom">Custom</SelectItem>
                </SelectContent>
              </Select>
              <Input placeholder="Base URL" value={form.base_url} onChange={(e) => setForm({ ...form, base_url: e.target.value })} />
              <Input placeholder="API Key" type="password" value={form.api_key} onChange={(e) => setForm({ ...form, api_key: e.target.value })} />
              <Button onClick={handleCreate} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">创建</Button>
            </div>
          </DialogContent>
        </Dialog>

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
                <Input
                  placeholder="Base URL"
                  value={editForm.base_url}
                  onChange={(e) => setEditForm((f) => ({ ...f, base_url: e.target.value }))}
                />
                <Input
                  placeholder="新的 API Key（留空则保持原密钥不变）"
                  type="password"
                  autoComplete="off"
                  value={editForm.api_key}
                  onChange={(e) => setEditForm((f) => ({ ...f, api_key: e.target.value }))}
                />
                <Button onClick={() => void saveEdit()} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">
                  保存
                </Button>
              </div>
            )}
          </DialogContent>
        </Dialog>
      </div>

      <div className="space-y-3">
        {providers.map((p) => {
          const conn = probeByPid[p.id];
          const hasKey = Boolean(p.api_key_masked);
          const m0 = firstEnabledModel(p.id);
          return (
            <Card key={p.id} className="overflow-hidden">
              <CardContent className="p-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:gap-4">
                <ProviderBrandAvatar providerCode={p.provider_code} displayName={p.display_name} size={44} className="hidden sm:block" />
                <div className="flex-1 min-w-0 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <ProviderBrandAvatar providerCode={p.provider_code} displayName={p.display_name} size={36} className="sm:hidden" />
                    <span className="font-medium">{p.display_name}</span>
                    <Badge variant="outline" className="text-[10px] font-mono">{p.provider_code}</Badge>
                    <Badge variant="secondary" className="text-[10px]">{p.provider_kind}</Badge>
                    <Badge
                      variant={hasKey ? "default" : "destructive"}
                      className={hasKey ? "text-[10px] bg-emerald-600/90 hover:bg-emerald-600" : "text-[10px]"}
                    >
                      {hasKey ? "Key 已配置" : "Key 未配置"}
                    </Badge>
                    {!p.enabled && <Badge variant="outline" className="text-[10px] text-muted-foreground">已禁用</Badge>}
                  </div>
                  {p.base_url && <div className="text-[11px] text-muted-foreground font-mono truncate">{p.base_url}</div>}
                  {hasKey && (
                    <div className="text-[10px] text-muted-foreground font-mono">
                      {/sk-|b\d{3}|api[_-]?key|key|\d{6}/i.test(p.api_key_masked || "") ? p.api_key_masked : "（密钥已保存，详情已脱敏）"}
                    </div>
                  )}
                  {conn && (
                    <div
                      className={[
                        "rounded-lg border px-3 py-2 text-[11px]",
                        conn.kind === "error"
                          ? "border-destructive/40 bg-destructive/10 text-destructive"
                          : conn.result.ok
                            ? "border-emerald-500/35 bg-emerald-500/10"
                            : "border-amber-500/40 bg-amber-500/10",
                      ].join(" ")}
                    >
                      {conn.kind === "error" ? (
                        <span className="whitespace-pre-wrap break-words">{conn.message}</span>
                      ) : (
                        <span>
                          <span className="font-medium">{conn.result.ok ? "连通成功" : "调用失败"}</span>
                          {conn.result.latency_ms != null && (
                            <span className="ml-2 font-mono text-muted-foreground">{conn.result.latency_ms}ms</span>
                          )}
                          {conn.result.message && (
                            <span className="block mt-1 text-muted-foreground">{conn.result.message}</span>
                          )}
                        </span>
                      )}
                    </div>
                  )}
                </div>
                <div className="flex flex-row sm:flex-col items-center sm:items-end gap-2 shrink-0">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="h-8 px-2"
                    disabled={probingId === p.id || !p.enabled}
                    title={m0 ? `使用模型 ${m0.model_code} 探测` : "需至少一个已启用模型"}
                    onClick={() => probeProvider(p)}
                  >
                    {probingId === p.id ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <>
                        <Wifi className="w-3.5 h-3.5 mr-1" />
                        连通
                      </>
                    )}
                  </Button>
                  <Button variant="outline" size="sm" className="h-8 px-2" onClick={() => openEdit(p)}>
                    <Pencil className="w-3.5 h-3.5 mr-1" /> 编辑
                  </Button>
                  <div className="flex items-center gap-1">
                    <Switch checked={p.enabled} onCheckedChange={() => toggleEnabled(p)} />
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-muted-foreground hover:text-destructive"
                      onClick={async () => {
                        await api.deleteProvider(p.id);
                        onRefresh();
                      }}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
        {providers.length === 0 && <p className="text-center text-muted-foreground py-10">暂无供应商，点击上方添加</p>}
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
  onRefresh: () => void;
}) {
  const [testingId, setTestingId] = useState<string | null>(null);
  const [connectivity, setConnectivity] = useState<Record<string, ModelConnectivityUi>>({});
  const [providerFilter, setProviderFilter] = useState<string>("__all__");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    provider_id: "",
    model_code: "",
    display_name: "",
    model_family: "",
    context_window: "",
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

  const handleCreate = async () => {
    if (!form.provider_id || !form.model_code || !form.display_name) return;
    await api.createModel({
      provider_id: form.provider_id || undefined,
      model_code: form.model_code.trim(),
      display_name: form.display_name.trim(),
      model_family: form.model_family.trim() || undefined,
      context_window: form.context_window ? Number(form.context_window) : undefined,
      enabled: form.enabled,
    });
    setOpen(false);
    setForm({
      provider_id: providerFilter !== "__all__" ? providerFilter : "",
      model_code: "",
      display_name: "",
      model_family: "",
      context_window: "",
      enabled: true,
    });
    onRefresh();
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <div className="flex items-center gap-2">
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
        </div>

        <div className="flex justify-end">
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
              placeholder="Model Code（火山方舟/DeepSeek 的模型ID，如 deepseek-chat、b844... 对应的 model_code 等）"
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
            return (
            <Card key={m.id}>
              <CardContent className="p-4 space-y-3">
                <div className="flex items-center gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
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
                      disabled={testingId === m.id}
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
                              [m.id]: { kind: "error", message: String(e), at: Date.now() },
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
                      onCheckedChange={async (v) => {
                        try {
                          await api.updateModel(m.id, { enabled: v });
                          onRefresh();
                        } catch (e) {
                          alert(String(e));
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
                        onRefresh();
                      }}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>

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
  onRefresh,
  variant = "workflow",
}: {
  providers: LLMProviderItem[];
  models: LLMModelItem[];
  policies: LLMRoutingPolicyItem[];
  onRefresh: () => void;
  variant?: "workflow" | "registry";
}) {
  const MODE_PRESETS = [
    { mode: "fast", label: "Fast" },
    { mode: "long_context", label: "Long context" },
    { mode: "balanced", label: "Balanced" },
    { mode: "default", label: "Default" },
  ] as const;

  const DISABLED_VALUE = "__disabled__";

  const safe = (s: string) => s.toLowerCase().replace(/[^a-z0-9_]+/g, "_").slice(0, 60);

  const providerById = useMemo(() => new Map(providers.map((p) => [p.id, p])), [providers]);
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

  useEffect(() => {
    const next: Record<string, Record<string, string>> = {};
    for (const tt of taskTypes) {
      next[tt] = {};
      for (const preset of MODE_PRESETS) {
        const existing = policyIndex.get(`${tt}||${preset.mode}`);
        if (!existing || !existing.enabled) {
          next[tt][preset.mode] = DISABLED_VALUE;
          continue;
        }
        if (existing.model_id) next[tt][preset.mode] = `m:${existing.model_id}`;
        else if (existing.provider_id) next[tt][preset.mode] = `p:${existing.provider_id}`;
        else next[tt][preset.mode] = DISABLED_VALUE;
      }
    }
    setDraft(next);
  }, [taskTypes, policyIndex]);

  const handleSaveAll = async () => {
    for (const tt of taskTypes) {
      for (const preset of MODE_PRESETS) {
        const selected = draft[tt]?.[preset.mode] ?? DISABLED_VALUE;
        const key = `${tt}||${preset.mode}`;
        const existing = policyIndex.get(key);

        if (selected === DISABLED_VALUE) {
          if (existing && existing.enabled) {
            await api.updateRoutingPolicy(existing.id, { enabled: false });
          }
          continue;
        }

        const priority = existing?.priority ?? 1000;
        const name = `Basic: ${taskLabel(tt)} / ${preset.label}`;

        if (selected.startsWith("m:")) {
          const modelId = selected.slice(2);
          const model = modelById.get(modelId);
          if (!model) continue;
          const provider_id = model.provider_id ?? null;
          const model_id = modelId;

          if (existing) {
            await api.updateRoutingPolicy(existing.id, { provider_id, model_id, enabled: true, priority, name });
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
            });
          }
        }
      }
    }
    await onRefresh();
  };

  const renderModeCell = (tt: string, preset: (typeof MODE_PRESETS)[number]) => {
    const value = draft[tt]?.[preset.mode] ?? DISABLED_VALUE;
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
          <SelectItem value={DISABLED_VALUE}>禁用</SelectItem>
          {enabledProviders.map((p) => (
            <SelectItem key={`p:${p.id}`} value={`p:${p.id}`}>
              <div className="flex items-center gap-2 min-w-0">
                <span
                  className="w-2.5 h-2.5 rounded-full shrink-0"
                  style={{ backgroundColor: `hsl(${hueFromString(p.provider_code)} 85% 55%)` }}
                />
                <div className="min-w-0">
                  <div className="text-[11px] font-medium truncate">{p.display_name}</div>
                  <div className="text-[10px] text-muted-foreground font-mono truncate">provider_default</div>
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

  if (variant === "registry") {
    return (
      <div className="space-y-3">
        <p className="text-sm text-muted-foreground leading-relaxed">
          以下为数据库中的全局策略行（<span className="font-mono">project_id</span> 为空）。可删除冗余项或核对{" "}
          <span className="font-mono">policy_code</span>
          ；日常调整请优先在「主流程路由」按业务块编辑。
        </p>
        {globalPolicies.length === 0 ? (
          <p className="text-center text-muted-foreground py-12 text-sm">暂无全局策略记录</p>
        ) : (
          <div className="space-y-2">
            {globalPolicies.map((p) => (
              <Card key={p.id}>
                <CardContent className="p-3 flex items-center gap-3">
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-medium truncate">{p.name}</div>
                    <div className="text-[11px] text-muted-foreground font-mono mt-1">
                      {p.task_type} · {p.mode} · {p.policy_code}
                      {!p.enabled && " · 已禁用"}
                    </div>
                  </div>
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
                </CardContent>
              </Card>
            ))}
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
            按业务块主次展示：每行任务在 Fast / Long context / Balanced / Default 四种模式下可分别选择「禁用」「走供应商默认」或「指定模型」。
          </div>
        </div>
        <Button
          className="bg-emerald-600 hover:bg-emerald-700 text-white shrink-0"
          onClick={() => { void handleSaveAll(); }}
          disabled={enabledProviders.length === 0 && enabledModels.length === 0}
        >
          保存全部
        </Button>
      </div>

      {enabledProviders.length === 0 && enabledModels.length === 0 && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-500/25 bg-amber-500/10 p-3 text-sm text-amber-900 dark:text-amber-200">
          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
          <div>当前没有可用的供应商或模型。请先在「供应商与模型」页添加并启用后再配置路由。</div>
        </div>
      )}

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
                  {MODE_PRESETS.map((pr) => (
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
                        {MODE_PRESETS.map((preset) => (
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
    <div className="rounded-2xl border border-border/80 bg-card px-4 py-4">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="text-xs text-muted-foreground">{label}</div>
          <div className="text-sm font-semibold text-foreground">{value}</div>
        </div>
        <div className="rounded-xl border border-border/80 bg-muted/40 p-2">
          <Icon className="h-4 w-4 text-emerald-600" />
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
