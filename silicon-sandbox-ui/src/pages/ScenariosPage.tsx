import { useEffect, useState } from "react";
import {
  Layers,
  Plus,
  Loader2,
  Trash2,
  CheckCircle,
  Upload as PublishIcon,
  Settings2,
  Pencil,
} from "lucide-react";
import {
  api,
  type ScenarioItem,
  type ScenarioRoleTemplateItem,
  type ScenarioRuleConfigItem,
  type ScenarioInteractionTemplateItem,
  type ScenarioGraphPolicyItem,
  type ScenarioReportTemplateItem,
} from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

const SCENARIO_TYPE_OPTIONS = [
  { value: "case_reasoning", label: "案件推理" },
  { value: "social_opinion", label: "舆情推演" },
  { value: "custom", label: "自定义" },
];

const JSON_EMPTY_OBJECT = "{}";

type RoleFormState = {
  role_type: string;
  display_name: string;
  entity_match_rules: string;
  config_json: string;
};

type RuleFormState = {
  config_json: string;
};

type InteractionFormState = {
  template_code: string;
  display_name: string;
  config_json: string;
};

type GraphPolicyFormState = {
  policy_code: string;
  display_name: string;
  config_json: string;
};

type ReportTemplateFormState = {
  template_code: string;
  display_name: string;
  config_json: string;
};

const initialRoleForm = (): RoleFormState => ({
  role_type: "",
  display_name: "",
  entity_match_rules: JSON_EMPTY_OBJECT,
  config_json: JSON_EMPTY_OBJECT,
});

const initialRuleForm = (): RuleFormState => ({
  config_json: JSON_EMPTY_OBJECT,
});

const initialInteractionForm = (): InteractionFormState => ({
  template_code: "",
  display_name: "",
  config_json: JSON_EMPTY_OBJECT,
});

const initialGraphPolicyForm = (): GraphPolicyFormState => ({
  policy_code: "",
  display_name: "",
  config_json: JSON_EMPTY_OBJECT,
});

const initialReportTemplateForm = (): ReportTemplateFormState => ({
  template_code: "",
  display_name: "",
  config_json: JSON_EMPTY_OBJECT,
});

function typeLabel(t: string) {
  return SCENARIO_TYPE_OPTIONS.find((s) => s.value === t)?.label ?? t;
}

function scenarioStatusLabel(s: ScenarioItem) {
  if (!s.enabled) return "已禁用";
  if (s.published_at) return "已发布";
  return "草稿";
}

function scenarioStatusVariant(s: ScenarioItem): "default" | "secondary" | "outline" {
  if (!s.enabled) return "secondary";
  if (s.published_at) return "default";
  return "outline";
}

function parseJsonObject(text: string, label: string): Record<string, unknown> {
  try {
    const parsed = JSON.parse(text || JSON_EMPTY_OBJECT) as unknown;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error(`${label} 必须是 JSON 对象`);
    }
    return parsed as Record<string, unknown>;
  } catch (error) {
    throw new Error(`${label} 不是合法 JSON: ${String(error)}`);
  }
}

function jsonText(value: unknown): string {
  try {
    return JSON.stringify(value ?? {}, null, 2);
  } catch {
    return JSON_EMPTY_OBJECT;
  }
}

export default function ScenariosPage() {
  const [scenarios, setScenarios] = useState<ScenarioItem[]>([]);
  const [selectedScenarioIds, setSelectedScenarioIds] = useState<string[]>([]);
  const [batchDeleting, setBatchDeleting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [editorOpen, setEditorOpen] = useState(false);
  const [activeScenario, setActiveScenario] = useState<ScenarioItem | null>(null);
  const [resourceLoading, setResourceLoading] = useState(false);

  const [roles, setRoles] = useState<ScenarioRoleTemplateItem[]>([]);
  const [rules, setRules] = useState<ScenarioRuleConfigItem[]>([]);
  const [interactions, setInteractions] = useState<ScenarioInteractionTemplateItem[]>([]);
  const [graphPolicies, setGraphPolicies] = useState<ScenarioGraphPolicyItem[]>([]);
  const [reportTemplates, setReportTemplates] = useState<ScenarioReportTemplateItem[]>([]);

  const [form, setForm] = useState({
    scenario_type: "",
    display_name: "",
    description: "",
  });

  const [roleForm, setRoleForm] = useState<RoleFormState>(initialRoleForm());
  const [ruleForm, setRuleForm] = useState<RuleFormState>(initialRuleForm());
  const [interactionForm, setInteractionForm] = useState<InteractionFormState>(initialInteractionForm());
  const [graphPolicyForm, setGraphPolicyForm] = useState<GraphPolicyFormState>(initialGraphPolicyForm());
  const [reportTemplateForm, setReportTemplateForm] = useState<ReportTemplateFormState>(initialReportTemplateForm());

  const resetSubresourceForms = () => {
    setRoleForm(initialRoleForm());
    setRuleForm(initialRuleForm());
    setInteractionForm(initialInteractionForm());
    setGraphPolicyForm(initialGraphPolicyForm());
    setReportTemplateForm(initialReportTemplateForm());
  };

  const load = () => {
    setLoading(true);
    api.listScenarios().then(setScenarios).catch(console.error).finally(() => setLoading(false));
  };

  const loadScenarioResources = async (scenarioId: string) => {
    setResourceLoading(true);
    try {
      const [roleItems, ruleItems, interactionItems, graphItems, reportItems] = await Promise.all([
        api.listScenarioRoles(scenarioId),
        api.listScenarioRules(scenarioId),
        api.listScenarioInteractions(scenarioId),
        api.listScenarioGraphPolicies(scenarioId),
        api.listScenarioReportTemplates(scenarioId),
      ]);
      setRoles(roleItems);
      setRules(ruleItems);
      setInteractions(interactionItems);
      setGraphPolicies(graphItems);
      setReportTemplates(reportItems);
    } catch (error) {
      alert(String(error));
    } finally {
      setResourceLoading(false);
    }
  };

  useEffect(load, []);

  const handleCreate = async () => {
    if (!form.scenario_type.trim() || !form.display_name.trim()) return;
    await api.createScenario({
      scenario_type: form.scenario_type.trim().toLowerCase(),
      display_name: form.display_name.trim(),
      description: form.description.trim() || undefined,
    });
    setOpen(false);
    setForm({ scenario_type: "", display_name: "", description: "" });
    load();
  };

  const handleValidate = async (id: string) => {
    try {
      const r = await api.validateScenario(id);
      if (r.valid) {
        alert("验证通过");
        return;
      }
      const lines = r.field_errors.map((e) => [e.field, e.message].filter(Boolean).join(": ") || JSON.stringify(e));
      alert(`验证失败:\n${lines.join("\n")}`);
    } catch (e) {
      alert(String(e));
    }
  };

  const handlePublish = async (id: string) => {
    try {
      await api.publishScenario(id);
      load();
    } catch (e) {
      alert(String(e));
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("确认删除此场景？")) return;
    await api.deleteScenario(id);
    setSelectedScenarioIds((prev) => prev.filter((item) => item !== id));
    if (activeScenario?.id === id) {
      setEditorOpen(false);
      setActiveScenario(null);
    }
    load();
  };

  const allSelected = scenarios.length > 0 && scenarios.every((s) => selectedScenarioIds.includes(s.id));

  const toggleSelectAll = (checked: boolean) => {
    if (checked) {
      setSelectedScenarioIds(scenarios.map((s) => s.id));
    } else {
      setSelectedScenarioIds([]);
    }
  };

  const toggleSelectOne = (scenarioId: string, checked: boolean) => {
    setSelectedScenarioIds((prev) => {
      if (checked) return Array.from(new Set([...prev, scenarioId]));
      return prev.filter((id) => id !== scenarioId);
    });
  };

  const handleBatchDelete = async () => {
    if (selectedScenarioIds.length === 0) return;
    if (!confirm(`确认批量删除 ${selectedScenarioIds.length} 个场景吗？`)) return;
    setBatchDeleting(true);
    try {
      for (const id of selectedScenarioIds) {
        await api.deleteScenario(id);
      }
      if (activeScenario && selectedScenarioIds.includes(activeScenario.id)) {
        setEditorOpen(false);
        setActiveScenario(null);
      }
      setSelectedScenarioIds([]);
      load();
    } finally {
      setBatchDeleting(false);
    }
  };

  const openScenarioEditor = async (scenario: ScenarioItem) => {
    setActiveScenario(scenario);
    resetSubresourceForms();
    setEditorOpen(true);
    await loadScenarioResources(scenario.id);
  };

  const refreshEditorData = async () => {
    if (!activeScenario) return;
    await loadScenarioResources(activeScenario.id);
    await load();
  };

  const handleCreateRole = async () => {
    if (!activeScenario) return;
    if (!roleForm.role_type.trim() || !roleForm.display_name.trim()) return;
    try {
      await api.createScenarioRole(activeScenario.id, {
        role_type: roleForm.role_type.trim(),
        display_name: roleForm.display_name.trim(),
        entity_match_rules: parseJsonObject(roleForm.entity_match_rules, "entity_match_rules"),
        config_json: parseJsonObject(roleForm.config_json, "config_json"),
      });
      setRoleForm(initialRoleForm());
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleEditRole = async (item: ScenarioRoleTemplateItem) => {
    if (!activeScenario) return;
    const displayName = window.prompt("角色显示名", item.display_name);
    if (displayName === null) return;
    const entityMatchRulesText = window.prompt("entity_match_rules(JSON)", jsonText(item.entity_match_rules));
    if (entityMatchRulesText === null) return;
    const configJsonText = window.prompt("config_json(JSON)", jsonText(item.config_json));
    if (configJsonText === null) return;
    try {
      await api.updateScenarioRole(activeScenario.id, item.id, {
        display_name: displayName,
        entity_match_rules: parseJsonObject(entityMatchRulesText, "entity_match_rules"),
        config_json: parseJsonObject(configJsonText, "config_json"),
      });
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleDeleteRole = async (item: ScenarioRoleTemplateItem) => {
    if (!activeScenario) return;
    if (!confirm(`确认删除角色模板 ${item.role_type} ?`)) return;
    await api.deleteScenarioRole(activeScenario.id, item.id);
    await refreshEditorData();
  };

  const handleCreateRule = async () => {
    if (!activeScenario) return;
    try {
      await api.createScenarioRule(activeScenario.id, {
        config_json: parseJsonObject(ruleForm.config_json, "config_json"),
      });
      setRuleForm(initialRuleForm());
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleEditRule = async (item: ScenarioRuleConfigItem) => {
    if (!activeScenario) return;
    const configText = window.prompt("config_json(JSON)", jsonText(item.config_json));
    if (configText === null) return;
    try {
      await api.updateScenarioRule(activeScenario.id, item.id, {
        config_json: parseJsonObject(configText, "config_json"),
      });
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleDeleteRule = async (item: ScenarioRuleConfigItem) => {
    if (!activeScenario) return;
    if (!confirm("确认删除该规则配置？")) return;
    await api.deleteScenarioRule(activeScenario.id, item.id);
    await refreshEditorData();
  };

  const handleCreateInteraction = async () => {
    if (!activeScenario) return;
    if (!interactionForm.template_code.trim() || !interactionForm.display_name.trim()) return;
    try {
      await api.createScenarioInteraction(activeScenario.id, {
        template_code: interactionForm.template_code.trim(),
        display_name: interactionForm.display_name.trim(),
        config_json: parseJsonObject(interactionForm.config_json, "config_json"),
      });
      setInteractionForm(initialInteractionForm());
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleEditInteraction = async (item: ScenarioInteractionTemplateItem) => {
    if (!activeScenario) return;
    const displayName = window.prompt("模板显示名", item.display_name);
    if (displayName === null) return;
    const configText = window.prompt("config_json(JSON)", jsonText(item.config_json));
    if (configText === null) return;
    try {
      await api.updateScenarioInteraction(activeScenario.id, item.id, {
        display_name: displayName,
        config_json: parseJsonObject(configText, "config_json"),
      });
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleDeleteInteraction = async (item: ScenarioInteractionTemplateItem) => {
    if (!activeScenario) return;
    if (!confirm(`确认删除互动模板 ${item.template_code} ?`)) return;
    await api.deleteScenarioInteraction(activeScenario.id, item.id);
    await refreshEditorData();
  };

  const handleCreateGraphPolicy = async () => {
    if (!activeScenario) return;
    if (!graphPolicyForm.policy_code.trim() || !graphPolicyForm.display_name.trim()) return;
    try {
      await api.createScenarioGraphPolicy(activeScenario.id, {
        policy_code: graphPolicyForm.policy_code.trim(),
        display_name: graphPolicyForm.display_name.trim(),
        config_json: parseJsonObject(graphPolicyForm.config_json, "config_json"),
      });
      setGraphPolicyForm(initialGraphPolicyForm());
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleEditGraphPolicy = async (item: ScenarioGraphPolicyItem) => {
    if (!activeScenario) return;
    const displayName = window.prompt("策略显示名", item.display_name);
    if (displayName === null) return;
    const configText = window.prompt("config_json(JSON)", jsonText(item.config_json));
    if (configText === null) return;
    try {
      await api.updateScenarioGraphPolicy(activeScenario.id, item.id, {
        display_name: displayName,
        config_json: parseJsonObject(configText, "config_json"),
      });
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleDeleteGraphPolicy = async (item: ScenarioGraphPolicyItem) => {
    if (!activeScenario) return;
    if (!confirm(`确认删除图谱策略 ${item.policy_code} ?`)) return;
    await api.deleteScenarioGraphPolicy(activeScenario.id, item.id);
    await refreshEditorData();
  };

  const handleCreateReportTemplate = async () => {
    if (!activeScenario) return;
    if (!reportTemplateForm.template_code.trim() || !reportTemplateForm.display_name.trim()) return;
    try {
      await api.createScenarioReportTemplate(activeScenario.id, {
        template_code: reportTemplateForm.template_code.trim(),
        display_name: reportTemplateForm.display_name.trim(),
        config_json: parseJsonObject(reportTemplateForm.config_json, "config_json"),
      });
      setReportTemplateForm(initialReportTemplateForm());
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleEditReportTemplate = async (item: ScenarioReportTemplateItem) => {
    if (!activeScenario) return;
    const displayName = window.prompt("模板显示名", item.display_name);
    if (displayName === null) return;
    const configText = window.prompt("config_json(JSON)", jsonText(item.config_json));
    if (configText === null) return;
    try {
      await api.updateScenarioReportTemplate(activeScenario.id, item.id, {
        display_name: displayName,
        config_json: parseJsonObject(configText, "config_json"),
      });
      await refreshEditorData();
    } catch (error) {
      alert(String(error));
    }
  };

  const handleDeleteReportTemplate = async (item: ScenarioReportTemplateItem) => {
    if (!activeScenario) return;
    if (!confirm(`确认删除报告模板 ${item.template_code} ?`)) return;
    await api.deleteScenarioReportTemplate(activeScenario.id, item.id);
    await refreshEditorData();
  };

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold">场景管理</h1>
          <p className="text-sm text-muted-foreground mt-1">定义仿真场景的角色、规则、交互和报告模板</p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={selectedScenarioIds.length === 0 || batchDeleting}
            onClick={() => { void handleBatchDelete(); }}
          >
            {batchDeleting ? <Loader2 className="w-4 h-4 mr-1.5 animate-spin" /> : <Trash2 className="w-4 h-4 mr-1.5" />}
            批量删除{selectedScenarioIds.length > 0 ? `（${selectedScenarioIds.length}）` : ""}
          </Button>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700 text-white">
                <Plus className="w-4 h-4 mr-1.5" /> 新建场景
              </Button>
            </DialogTrigger>
            <DialogContent>
            <DialogHeader>
              <DialogTitle>创建新场景</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 pt-2">
              <div className="space-y-1.5">
                <label className="text-xs text-muted-foreground">场景类型标识（英文，唯一）</label>
                <Input
                  placeholder="例如 my_scenario_01"
                  value={form.scenario_type}
                  onChange={(e) => setForm({ ...form, scenario_type: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs text-muted-foreground">显示名称</label>
                <Input
                  placeholder="场景名称"
                  value={form.display_name}
                  onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs text-muted-foreground">类型模板（可选，用于快速填入标识）</label>
                <Select
                  onValueChange={(v) => {
                    if (v === "custom") return;
                    setForm((f) => ({ ...f, scenario_type: v }));
                  }}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="选择预设类型标识" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="case_reasoning">案件推理（case_reasoning）</SelectItem>
                    <SelectItem value="social_opinion">舆情推演（social_opinion）</SelectItem>
                    <SelectItem value="custom">自定义（不修改上方输入）</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs text-muted-foreground">描述（可选）</label>
                <Input
                  placeholder="描述"
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                />
              </div>
              <Button onClick={handleCreate} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">
                创建
              </Button>
            </div>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      <Dialog open={editorOpen} onOpenChange={setEditorOpen}>
        <DialogContent className="max-w-5xl">
          <DialogHeader>
            <DialogTitle>
              场景子资源编辑
              {activeScenario ? (
                <span className="text-xs text-muted-foreground ml-2 font-normal">
                  {activeScenario.display_name} ({activeScenario.scenario_type})
                </span>
              ) : null}
            </DialogTitle>
          </DialogHeader>

          {resourceLoading ? (
            <div className="flex justify-center py-16">
              <Loader2 className="w-6 h-6 animate-spin text-emerald-500" />
            </div>
          ) : (
            <Tabs defaultValue="roles">
              <TabsList className="grid grid-cols-5 w-full">
                <TabsTrigger value="roles">角色</TabsTrigger>
                <TabsTrigger value="rules">规则</TabsTrigger>
                <TabsTrigger value="interactions">互动模板</TabsTrigger>
                <TabsTrigger value="graph">图谱策略</TabsTrigger>
                <TabsTrigger value="reports">报告模板</TabsTrigger>
              </TabsList>

              <TabsContent value="roles" className="space-y-3 max-h-[60vh] overflow-y-auto pr-1">
                <Card>
                  <CardContent className="p-3 space-y-2">
                    <div className="text-xs text-muted-foreground">新增角色模板</div>
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        placeholder="role_type"
                        value={roleForm.role_type}
                        onChange={(e) => setRoleForm((prev) => ({ ...prev, role_type: e.target.value }))}
                      />
                      <Input
                        placeholder="display_name"
                        value={roleForm.display_name}
                        onChange={(e) => setRoleForm((prev) => ({ ...prev, display_name: e.target.value }))}
                      />
                    </div>
                    <Textarea
                      rows={4}
                      placeholder="entity_match_rules JSON"
                      value={roleForm.entity_match_rules}
                      onChange={(e) => setRoleForm((prev) => ({ ...prev, entity_match_rules: e.target.value }))}
                    />
                    <Textarea
                      rows={4}
                      placeholder="config_json JSON"
                      value={roleForm.config_json}
                      onChange={(e) => setRoleForm((prev) => ({ ...prev, config_json: e.target.value }))}
                    />
                    <Button size="sm" onClick={handleCreateRole}>新增角色模板</Button>
                  </CardContent>
                </Card>

                {roles.map((item) => (
                  <Card key={item.id}>
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">{item.display_name}</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.role_type}</div>
                      </div>
                      <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => handleEditRole(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => handleDeleteRole(item)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </CardContent>
                  </Card>
                ))}
              </TabsContent>

              <TabsContent value="rules" className="space-y-3 max-h-[60vh] overflow-y-auto pr-1">
                <Card>
                  <CardContent className="p-3 space-y-2">
                    <div className="text-xs text-muted-foreground">新增规则配置</div>
                    <Textarea
                      rows={6}
                      placeholder="config_json JSON"
                      value={ruleForm.config_json}
                      onChange={(e) => setRuleForm({ config_json: e.target.value })}
                    />
                    <Button size="sm" onClick={handleCreateRule}>新增规则配置</Button>
                  </CardContent>
                </Card>

                {rules.map((item) => (
                  <Card key={item.id}>
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">规则配置</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.id}</div>
                      </div>
                      <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => handleEditRule(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => handleDeleteRule(item)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </CardContent>
                  </Card>
                ))}
              </TabsContent>

              <TabsContent value="interactions" className="space-y-3 max-h-[60vh] overflow-y-auto pr-1">
                <Card>
                  <CardContent className="p-3 space-y-2">
                    <div className="text-xs text-muted-foreground">新增互动模板</div>
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        placeholder="template_code"
                        value={interactionForm.template_code}
                        onChange={(e) => setInteractionForm((prev) => ({ ...prev, template_code: e.target.value }))}
                      />
                      <Input
                        placeholder="display_name"
                        value={interactionForm.display_name}
                        onChange={(e) => setInteractionForm((prev) => ({ ...prev, display_name: e.target.value }))}
                      />
                    </div>
                    <Textarea
                      rows={5}
                      placeholder="config_json JSON"
                      value={interactionForm.config_json}
                      onChange={(e) => setInteractionForm((prev) => ({ ...prev, config_json: e.target.value }))}
                    />
                    <Button size="sm" onClick={handleCreateInteraction}>新增互动模板</Button>
                  </CardContent>
                </Card>

                {interactions.map((item) => (
                  <Card key={item.id}>
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">{item.display_name}</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.template_code}</div>
                      </div>
                      <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => handleEditInteraction(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => handleDeleteInteraction(item)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </CardContent>
                  </Card>
                ))}
              </TabsContent>

              <TabsContent value="graph" className="space-y-3 max-h-[60vh] overflow-y-auto pr-1">
                <Card>
                  <CardContent className="p-3 space-y-2">
                    <div className="text-xs text-muted-foreground">新增图谱策略</div>
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        placeholder="policy_code"
                        value={graphPolicyForm.policy_code}
                        onChange={(e) => setGraphPolicyForm((prev) => ({ ...prev, policy_code: e.target.value }))}
                      />
                      <Input
                        placeholder="display_name"
                        value={graphPolicyForm.display_name}
                        onChange={(e) => setGraphPolicyForm((prev) => ({ ...prev, display_name: e.target.value }))}
                      />
                    </div>
                    <Textarea
                      rows={5}
                      placeholder="config_json JSON"
                      value={graphPolicyForm.config_json}
                      onChange={(e) => setGraphPolicyForm((prev) => ({ ...prev, config_json: e.target.value }))}
                    />
                    <Button size="sm" onClick={handleCreateGraphPolicy}>新增图谱策略</Button>
                  </CardContent>
                </Card>

                {graphPolicies.map((item) => (
                  <Card key={item.id}>
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">{item.display_name}</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.policy_code}</div>
                      </div>
                      <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => handleEditGraphPolicy(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => handleDeleteGraphPolicy(item)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </CardContent>
                  </Card>
                ))}
              </TabsContent>

              <TabsContent value="reports" className="space-y-3 max-h-[60vh] overflow-y-auto pr-1">
                <Card>
                  <CardContent className="p-3 space-y-2">
                    <div className="text-xs text-muted-foreground">新增报告模板</div>
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        placeholder="template_code"
                        value={reportTemplateForm.template_code}
                        onChange={(e) => setReportTemplateForm((prev) => ({ ...prev, template_code: e.target.value }))}
                      />
                      <Input
                        placeholder="display_name"
                        value={reportTemplateForm.display_name}
                        onChange={(e) => setReportTemplateForm((prev) => ({ ...prev, display_name: e.target.value }))}
                      />
                    </div>
                    <Textarea
                      rows={5}
                      placeholder="config_json JSON"
                      value={reportTemplateForm.config_json}
                      onChange={(e) => setReportTemplateForm((prev) => ({ ...prev, config_json: e.target.value }))}
                    />
                    <Button size="sm" onClick={handleCreateReportTemplate}>新增报告模板</Button>
                  </CardContent>
                </Card>

                {reportTemplates.map((item) => (
                  <Card key={item.id}>
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">{item.display_name}</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.template_code}</div>
                      </div>
                      <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => handleEditReportTemplate(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => handleDeleteReportTemplate(item)}>
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </CardContent>
                  </Card>
                ))}
              </TabsContent>
            </Tabs>
          )}
        </DialogContent>
      </Dialog>

      {loading ? (
        <div className="flex justify-center py-20">
          <Loader2 className="w-6 h-6 animate-spin text-emerald-500" />
        </div>
      ) : scenarios.length === 0 ? (
        <div className="text-center py-20 text-muted-foreground">
          <Layers className="w-12 h-12 mx-auto mb-3 opacity-30" />
          <p>暂无场景定义</p>
        </div>
      ) : (
        <div className="space-y-3">
          <label className="text-xs text-muted-foreground inline-flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={allSelected}
              onChange={(e) => toggleSelectAll(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-border bg-background"
            />
            全选场景
          </label>
          {scenarios.map((s) => (
            <Card key={s.id}>
              <CardContent className="p-4 flex items-center gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <input
                      type="checkbox"
                      checked={selectedScenarioIds.includes(s.id)}
                      onChange={(e) => toggleSelectOne(s.id, e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-border bg-background"
                      title="加入批量删除"
                    />
                    <span className="font-medium">{s.display_name}</span>
                    <Badge variant="outline" className="text-[10px] shrink-0 border-emerald-500/40 text-emerald-600 dark:text-emerald-400">
                      {typeLabel(s.scenario_type)}
                    </Badge>
                    <span className="text-[10px] text-muted-foreground font-mono shrink-0">{s.scenario_type}</span>
                    <Badge variant={scenarioStatusVariant(s)} className="text-[10px] shrink-0">
                      {scenarioStatusLabel(s)}
                    </Badge>
                    <span className="text-[10px] text-muted-foreground font-mono shrink-0">v{s.version_no}</span>
                  </div>
                  {s.description && <p className="text-xs text-muted-foreground">{s.description}</p>}
                  <div className="text-[10px] text-muted-foreground mt-1 font-mono">{formatDate(s.updated_at)}</div>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <Button variant="ghost" size="icon" className="h-7 w-7" title="子资源编辑" onClick={() => openScenarioEditor(s)}>
                    <Settings2 className="w-3.5 h-3.5" />
                  </Button>
                  <Button variant="ghost" size="icon" className="h-7 w-7" title="验证" onClick={() => handleValidate(s.id)}>
                    <CheckCircle className="w-3.5 h-3.5" />
                  </Button>
                  <Button variant="ghost" size="icon" className="h-7 w-7" title="发布" onClick={() => handlePublish(s.id)}>
                    <PublishIcon className="w-3.5 h-3.5" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 text-muted-foreground hover:text-destructive"
                    title="删除"
                    onClick={() => handleDelete(s.id)}
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
