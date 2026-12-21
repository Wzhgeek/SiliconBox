import { useEffect, useState, useCallback } from "react";
import { scenarioBlurb } from "@/lib/scenario-blurbs";
import { toast } from "sonner";
import { createPortal } from "react-dom";
import { confirm as confirmDialog } from "@/lib/confirm";
import { toastApiError } from "@/lib/errors";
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
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { JsonKeyValueOrRawEditor } from "@/components/scenario/JsonKeyValueOrRawEditor";

const SCENARIO_TYPE_OPTIONS = [
  { value: "case_reasoning", label: "案件推理" },
  { value: "social_opinion", label: "舆情推演" },
  { value: "world_cup_sim", label: "世界杯叙事推演" },
  { value: "peer_review", label: "论文审稿推演" },
  { value: "three_kingdoms", label: "三国演义叙事" },
  { value: "custom", label: "自定义" },
];

const JSON_EMPTY_OBJECT = "{}";

type SubEditKind = "role" | "rule" | "interaction" | "graph" | "report";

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
  const raw = (text ?? "").trim();
  const toParse = raw.length === 0 ? JSON_EMPTY_OBJECT : raw;
  try {
    const parsed = JSON.parse(toParse) as unknown;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error(`${label} 必须是 JSON 对象（可用空对象 {}）`);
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

/** 子资源「新增」后列表在可滚动区下方，用滚动避免误以为未生效 */
function scrollToSubresourceListItem(id: string) {
  const el = typeof document !== "undefined" ? document.getElementById(id) : null;
  if (!el) return;
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    });
  });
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
  /** 子资源编辑弹窗内 Tab；与 defaultValue 解耦，避免刷新数据时卸载 Tabs 后回到「角色」 */
  const [editorResourceTab, setEditorResourceTab] = useState("roles");
  const [interactionCreateBusy, setInteractionCreateBusy] = useState(false);
  const [graphCreateBusy, setGraphCreateBusy] = useState(false);
  const [reportCreateBusy, setReportCreateBusy] = useState(false);

  /** 侧滑面板：应用内编辑子资源（替代 window.prompt，在预览/内嵌环境也可用） */
  const [subEditOpen, setSubEditOpen] = useState(false);
  const [subEditKind, setSubEditKind] = useState<SubEditKind | null>(null);
  const [subEditId, setSubEditId] = useState<string | null>(null);
  const [subEditBusy, setSubEditBusy] = useState(false);
  const [dDisplayName, setDDisplayName] = useState("");
  const [dCodeReadonly, setDCodeReadonly] = useState(""); // role_type / template_code / policy_code
  const [dEntityMatchRules, setDEntityMatchRules] = useState("");
  const [dConfigJson, setDConfigJson] = useState("");

  const dismissSubEdit = useCallback(() => {
    if (subEditBusy) return;
    setSubEditOpen(false);
    setSubEditKind(null);
    setSubEditId(null);
  }, [subEditBusy]);

  /** 关主弹窗时一并收拢侧栏，避免状态残留 */
  const handleEditorDialogOpenChange = useCallback(
    (open: boolean) => {
      if (!open) {
        if (subEditOpen) {
          setSubEditOpen(false);
          setSubEditKind(null);
          setSubEditId(null);
        }
        setEditorOpen(false);
        return;
      }
      setEditorOpen(true);
    },
    [subEditOpen],
  );

  useEffect(() => {
    if (!subEditOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !subEditBusy) {
        e.preventDefault();
        dismissSubEdit();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [subEditOpen, subEditBusy, dismissSubEdit]);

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

  const loadScenarioResources = async (
    scenarioId: string,
    options?: { refetching?: boolean },
  ) => {
    const refetching = options?.refetching === true;
    if (!refetching) {
      setResourceLoading(true);
    }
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
      toastApiError(error, "加载场景资源失败");
    } finally {
      if (!refetching) {
        setResourceLoading(false);
      }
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
        toast.success("验证通过");
        return;
      }
      const lines = r.field_errors.map((e) => [e.field, e.message].filter(Boolean).join(": ") || JSON.stringify(e));
      toast.error(`验证失败:\n${lines.join("\n")}`);
    } catch (e) {
      toastApiError(e, "验证失败");
    }
  };

  const handlePublish = async (id: string) => {
    try {
      await api.publishScenario(id);
      load();
    } catch (e) {
      toastApiError(e, "发布失败");
    }
  };

  const handleDelete = async (id: string) => {
    const scene = scenarios.find((s) => s.id === id);
    const ok = await confirmDialog({
      title: "确认删除此场景？",
      description: scene ? `将删除「${scene.display_name}」及其角色模板、规则、互动、图谱策略和报告模板。已使用该场景的项目不会被删除但可能无法正常运行。` : "已使用该场景的项目可能受影响。",
      danger: true,
      confirmText: "删除场景",
    });
    if (!ok) return;
    try {
      await api.deleteScenario(id);
    } catch (err) {
      toastApiError(err, "删除场景失败");
      return;
    }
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
    const names = selectedScenarioIds.map((id) => scenarios.find((s) => s.id === id)?.display_name).filter((x): x is string => Boolean(x));
    const ok = await confirmDialog({
      title: `确认批量删除 ${selectedScenarioIds.length} 个场景？`,
      description: "影响使用这些场景的存量项目，项目本身不会被删除。",
      affectedItems: names.length > 0 ? names : undefined,
      danger: true,
      confirmText: `确认删除 ${selectedScenarioIds.length} 个`,
      requireText: selectedScenarioIds.length >= 3 ? "DELETE" : undefined,
    });
    if (!ok) return;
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
    setEditorResourceTab("roles");
    resetSubresourceForms();
    setEditorOpen(true);
    await loadScenarioResources(scenario.id);
  };

  const refreshEditorData = async () => {
    if (!activeScenario) return;
    await loadScenarioResources(activeScenario.id, { refetching: true });
    await load();
  };

  const handleCreateRole = async () => {
    if (!activeScenario) return;
    if (!roleForm.role_type.trim() || !roleForm.display_name.trim()) {
      toast.error("请填写 role_type 与 display_name");
      return;
    }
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
      toastApiError(error, "创建角色模板失败");
    }
  };

  const openSubEditRole = (item: ScenarioRoleTemplateItem) => {
    setSubEditKind("role");
    setSubEditId(item.id);
    setDDisplayName(item.display_name);
    setDCodeReadonly(item.role_type);
    setDEntityMatchRules(jsonText(item.entity_match_rules));
    setDConfigJson(jsonText(item.config_json));
    setSubEditOpen(true);
  };

  const openSubEditRule = (item: ScenarioRuleConfigItem) => {
    setSubEditKind("rule");
    setSubEditId(item.id);
    setDCodeReadonly(item.id);
    setDDisplayName("");
    setDEntityMatchRules("");
    setDConfigJson(jsonText(item.config_json));
    setSubEditOpen(true);
  };

  const openSubEditInteraction = (item: ScenarioInteractionTemplateItem) => {
    setSubEditKind("interaction");
    setSubEditId(item.id);
    setDDisplayName(item.display_name);
    setDCodeReadonly(item.template_code);
    setDEntityMatchRules("");
    setDConfigJson(jsonText(item.config_json));
    setSubEditOpen(true);
  };

  const openSubEditGraph = (item: ScenarioGraphPolicyItem) => {
    setSubEditKind("graph");
    setSubEditId(item.id);
    setDDisplayName(item.display_name);
    setDCodeReadonly(item.policy_code);
    setDEntityMatchRules("");
    setDConfigJson(jsonText(item.config_json));
    setSubEditOpen(true);
  };

  const openSubEditReport = (item: ScenarioReportTemplateItem) => {
    setSubEditKind("report");
    setSubEditId(item.id);
    setDDisplayName(item.display_name);
    setDCodeReadonly(item.template_code);
    setDEntityMatchRules("");
    setDConfigJson(jsonText(item.config_json));
    setSubEditOpen(true);
  };

  const submitSubEdit = async () => {
    if (!activeScenario || !subEditId || !subEditKind) return;
    if (subEditKind === "role" || subEditKind === "interaction" || subEditKind === "graph" || subEditKind === "report") {
      if (!dDisplayName.trim()) {
        toast.error("请填写显示名");
        return;
      }
    }
    setSubEditBusy(true);
    try {
      switch (subEditKind) {
        case "role":
          await api.updateScenarioRole(activeScenario.id, subEditId, {
            display_name: dDisplayName.trim(),
            entity_match_rules: parseJsonObject(dEntityMatchRules, "entity_match_rules"),
            config_json: parseJsonObject(dConfigJson, "config_json"),
          });
          break;
        case "rule":
          await api.updateScenarioRule(activeScenario.id, subEditId, {
            config_json: parseJsonObject(dConfigJson, "config_json"),
          });
          break;
        case "interaction":
          await api.updateScenarioInteraction(activeScenario.id, subEditId, {
            display_name: dDisplayName.trim(),
            config_json: parseJsonObject(dConfigJson, "config_json"),
          });
          break;
        case "graph":
          await api.updateScenarioGraphPolicy(activeScenario.id, subEditId, {
            display_name: dDisplayName.trim(),
            config_json: parseJsonObject(dConfigJson, "config_json"),
          });
          break;
        case "report":
          await api.updateScenarioReportTemplate(activeScenario.id, subEditId, {
            display_name: dDisplayName.trim(),
            config_json: parseJsonObject(dConfigJson, "config_json"),
          });
          break;
        default:
          break;
      }
      await refreshEditorData();
      dismissSubEdit();
    } catch (error) {
      toastApiError(error, "保存修改失败");
    } finally {
      setSubEditBusy(false);
    }
  };

  const handleDeleteRole = async (item: ScenarioRoleTemplateItem) => {
    if (!activeScenario) return;
    const ok = await confirmDialog({
      title: `确认删除角色模板？`,
      description: `将从「${activeScenario.display_name}」场景中删除角色模板 「${item.role_type}」。`,
      danger: true,
      confirmText: "删除",
    });
    if (!ok) return;
    try {
      await api.deleteScenarioRole(activeScenario.id, item.id);
      await refreshEditorData();
    } catch (err) {
      toastApiError(err, "删除角色模板失败");
    }
  };

  const handleCreateRule = async () => {
    if (!activeScenario) return;
    try {
      const created = await api.createScenarioRule(activeScenario.id, {
        config_json: parseJsonObject(ruleForm.config_json, "config_json"),
      });
      setRuleForm(initialRuleForm());
      await refreshEditorData();
      scrollToSubresourceListItem(`subresource-rule-${created.id}`);
    } catch (error) {
      toastApiError(error, "创建规则失败");
    }
  };

  const handleDeleteRule = async (item: ScenarioRuleConfigItem) => {
    if (!activeScenario) return;
    const ok = await confirmDialog({
      title: "确认删除规则配置？",
      description: `从「${activeScenario.display_name}」场景中删除当前规则配置。`,
      danger: true,
      confirmText: "删除",
    });
    if (!ok) return;
    try {
      await api.deleteScenarioRule(activeScenario.id, item.id);
      await refreshEditorData();
    } catch (err) {
      toastApiError(err, "删除规则配置失败");
    }
  };

  const handleCreateInteraction = async () => {
    if (!activeScenario) return;
    if (!interactionForm.template_code.trim() || !interactionForm.display_name.trim()) {
      toast.error("请填写 template_code 与 display_name");
      return;
    }
    setInteractionCreateBusy(true);
    try {
      const created = await api.createScenarioInteraction(activeScenario.id, {
        template_code: interactionForm.template_code.trim(),
        display_name: interactionForm.display_name.trim(),
        config_json: parseJsonObject(interactionForm.config_json, "config_json"),
      });
      setInteractionForm(initialInteractionForm());
      await refreshEditorData();
      scrollToSubresourceListItem(`subresource-interaction-${created.id}`);
    } catch (error) {
      toastApiError(error, "创建互动模板失败");
    } finally {
      setInteractionCreateBusy(false);
    }
  };

  const handleDeleteInteraction = async (item: ScenarioInteractionTemplateItem) => {
    if (!activeScenario) return;
    const ok = await confirmDialog({
      title: "确认删除互动模板？",
      description: `从「${activeScenario.display_name}」场景中删除互动模板 「${item.template_code}」。`,
      danger: true,
      confirmText: "删除",
    });
    if (!ok) return;
    try {
      await api.deleteScenarioInteraction(activeScenario.id, item.id);
      await refreshEditorData();
    } catch (err) {
      toastApiError(err, "删除互动模板失败");
    }
  };

  const handleCreateGraphPolicy = async () => {
    if (!activeScenario) return;
    if (!graphPolicyForm.policy_code.trim() || !graphPolicyForm.display_name.trim()) {
      toast.error("请填写 policy_code 与 display_name");
      return;
    }
    setGraphCreateBusy(true);
    try {
      const created = await api.createScenarioGraphPolicy(activeScenario.id, {
        policy_code: graphPolicyForm.policy_code.trim(),
        display_name: graphPolicyForm.display_name.trim(),
        config_json: parseJsonObject(graphPolicyForm.config_json, "config_json"),
      });
      setGraphPolicyForm(initialGraphPolicyForm());
      await refreshEditorData();
      scrollToSubresourceListItem(`subresource-graph-${created.id}`);
    } catch (error) {
      toastApiError(error, "创建图谱策略失败");
    } finally {
      setGraphCreateBusy(false);
    }
  };

  const handleDeleteGraphPolicy = async (item: ScenarioGraphPolicyItem) => {
    if (!activeScenario) return;
    const ok = await confirmDialog({
      title: "确认删除图谱策略？",
      description: `从「${activeScenario.display_name}」场景中删除图谱策略 「${item.policy_code}」。`,
      danger: true,
      confirmText: "删除",
    });
    if (!ok) return;
    try {
      await api.deleteScenarioGraphPolicy(activeScenario.id, item.id);
      await refreshEditorData();
    } catch (err) {
      toastApiError(err, "删除图谱策略失败");
    }
  };

  const handleCreateReportTemplate = async () => {
    if (!activeScenario) return;
    if (!reportTemplateForm.template_code.trim() || !reportTemplateForm.display_name.trim()) {
      toast.error("请填写 template_code 与 display_name");
      return;
    }
    setReportCreateBusy(true);
    try {
      const created = await api.createScenarioReportTemplate(activeScenario.id, {
        template_code: reportTemplateForm.template_code.trim(),
        display_name: reportTemplateForm.display_name.trim(),
        config_json: parseJsonObject(reportTemplateForm.config_json, "config_json"),
      });
      setReportTemplateForm(initialReportTemplateForm());
      await refreshEditorData();
      scrollToSubresourceListItem(`subresource-report-${created.id}`);
    } catch (error) {
      toastApiError(error, "创建报告模板失败");
    } finally {
      setReportCreateBusy(false);
    }
  };

  const handleDeleteReportTemplate = async (item: ScenarioReportTemplateItem) => {
    if (!activeScenario) return;
    const ok = await confirmDialog({
      title: "确认删除报告模板？",
      description: `从「${activeScenario.display_name}」场景中删除报告模板 「${item.template_code}」。`,
      danger: true,
      confirmText: "删除",
    });
    if (!ok) return;
    try {
      await api.deleteScenarioReportTemplate(activeScenario.id, item.id);
      await refreshEditorData();
    } catch (err) {
      toastApiError(err, "删除报告模板失败");
    }
  };

  return (
    <div className="min-h-full bg-blueprint">
      <div className="mx-auto w-full max-w-[1320px] px-5 pb-14 pt-6 sm:px-8 lg:px-10 lg:pt-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between mb-7">
        <div className="min-w-0">
          <p className="bp-kicker flex items-center gap-2">
            <span aria-hidden="true" className="h-px w-5 bg-primary" />
            Scenarios · 场景库
          </p>
          <h1 className="mt-2 text-[28px] font-semibold leading-tight tracking-[-0.01em] sm:text-[32px]">场景库</h1>
          <p className="text-[14px] leading-relaxed text-muted-foreground mt-2 max-w-2xl">管理可复用的推演场景：定义角色、规则、交互与报告模板，新项目可直接套用，也支持导出、校验与版本化维护。</p>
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
                    <SelectItem value="world_cup_sim">世界杯叙事（world_cup_sim）</SelectItem>
                    <SelectItem value="peer_review">论文审稿（peer_review）</SelectItem>
                    <SelectItem value="three_kingdoms">三国演义（three_kingdoms）</SelectItem>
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

      {editorOpen && subEditOpen ? (
        <div className="fixed inset-0 z-40 bg-black/80" aria-hidden />
      ) : null}
      <Dialog open={editorOpen} onOpenChange={handleEditorDialogOpenChange} modal={!subEditOpen}>
        <DialogContent
          className="max-w-5xl"
          onPointerDownOutside={(e) => {
            if (subEditOpen) e.preventDefault();
          }}
          onInteractOutside={(e) => {
            if (subEditOpen) e.preventDefault();
          }}
          onEscapeKeyDown={(e) => {
            if (subEditOpen) {
              e.preventDefault();
              dismissSubEdit();
            }
          }}
        >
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
            <Tabs value={editorResourceTab} onValueChange={setEditorResourceTab}>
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
                    <Button type="button" size="sm" onClick={() => void handleCreateRole()}>
                      新增角色模板
                    </Button>
                  </CardContent>
                </Card>

                {roles.map((item) => (
                  <Card key={item.id}>
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">{item.display_name}</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.role_type}</div>
                      </div>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7" onClick={() => openSubEditRole(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => void handleDeleteRole(item)}>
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
                    <Button type="button" size="sm" onClick={() => void handleCreateRule()}>
                      新增规则配置
                    </Button>
                  </CardContent>
                </Card>

                {rules.map((item) => (
                  <Card key={item.id} id={`subresource-rule-${item.id}`} className="scroll-mt-2">
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">规则配置</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.id}</div>
                      </div>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7" onClick={() => openSubEditRule(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => void handleDeleteRule(item)}>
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
                      placeholder="config_json JSON（可留空，保存为 {}）"
                      value={interactionForm.config_json}
                      onChange={(e) => setInteractionForm((prev) => ({ ...prev, config_json: e.target.value }))}
                    />
                    <p className="text-[10px] text-muted-foreground leading-snug">
                      留空或只含空格/换行会按空对象 <span className="font-mono">{"{}"}</span> 提交，与后端默认一致。
                    </p>
                    <Button
                      type="button"
                      size="sm"
                      disabled={interactionCreateBusy}
                      onClick={() => void handleCreateInteraction()}
                    >
                      {interactionCreateBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                      新增互动模板
                    </Button>
                  </CardContent>
                </Card>

                {interactions.length === 0 && (
                  <p className="text-xs text-muted-foreground text-center py-2 border border-dashed border-border rounded-md">
                    暂无模板。请填写 <span className="font-mono">template_code</span> 与
                    <span className="font-mono"> display_name</span> 后点「新增互动模板」。与「规则」不同，此处须填编码与名称；成功后会自动滚到对应条目。
                  </p>
                )}
                {interactions.map((item) => (
                  <Card key={item.id} id={`subresource-interaction-${item.id}`} className="scroll-mt-2">
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">{item.display_name}</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.template_code}</div>
                      </div>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7" onClick={() => openSubEditInteraction(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => void handleDeleteInteraction(item)}>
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
                      placeholder="config_json JSON（可留空，保存为 {}）"
                      value={graphPolicyForm.config_json}
                      onChange={(e) => setGraphPolicyForm((prev) => ({ ...prev, config_json: e.target.value }))}
                    />
                    <p className="text-[10px] text-muted-foreground leading-snug">
                      留空或只含空格/换行会按空对象 <span className="font-mono">{"{}"}</span> 提交，与后端默认一致。
                    </p>
                    <Button
                      type="button"
                      size="sm"
                      disabled={graphCreateBusy}
                      onClick={() => void handleCreateGraphPolicy()}
                    >
                      {graphCreateBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                      新增图谱策略
                    </Button>
                  </CardContent>
                </Card>

                {graphPolicies.length === 0 && (
                  <p className="text-xs text-muted-foreground text-center py-2 border border-dashed border-border rounded-md">
                    暂无策略。请填写 <span className="font-mono">policy_code</span> 与
                    <span className="font-mono"> display_name</span> 后点「新增图谱策略」。
                  </p>
                )}
                {graphPolicies.map((item) => (
                  <Card key={item.id} id={`subresource-graph-${item.id}`} className="scroll-mt-2">
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">{item.display_name}</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.policy_code}</div>
                      </div>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7" onClick={() => openSubEditGraph(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => void handleDeleteGraphPolicy(item)}>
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
                      placeholder="config_json JSON（可留空，保存为 {}）"
                      value={reportTemplateForm.config_json}
                      onChange={(e) => setReportTemplateForm((prev) => ({ ...prev, config_json: e.target.value }))}
                    />
                    <p className="text-[10px] text-muted-foreground leading-snug">
                      留空或只含空格/换行会按空对象 <span className="font-mono">{"{}"}</span> 提交，与后端默认一致。
                    </p>
                    <Button
                      type="button"
                      size="sm"
                      disabled={reportCreateBusy}
                      onClick={() => void handleCreateReportTemplate()}
                    >
                      {reportCreateBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                      新增报告模板
                    </Button>
                  </CardContent>
                </Card>

                {reportTemplates.length === 0 && (
                  <p className="text-xs text-muted-foreground text-center py-2 border border-dashed border-border rounded-md">
                    暂无报告模板。请填写 <span className="font-mono">template_code</span> 与
                    <span className="font-mono"> display_name</span> 后点「新增报告模板」。
                  </p>
                )}
                {reportTemplates.map((item) => (
                  <Card key={item.id} id={`subresource-report-${item.id}`} className="scroll-mt-2">
                    <CardContent className="p-3 flex items-center gap-2">
                      <div className="flex-1 min-w-0">
                        <div className="font-medium text-sm">{item.display_name}</div>
                        <div className="text-xs text-muted-foreground font-mono">{item.template_code}</div>
                      </div>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7" onClick={() => openSubEditReport(item)}>
                        <Pencil className="w-3.5 h-3.5" />
                      </Button>
                      <Button type="button" variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" onClick={() => void handleDeleteReportTemplate(item)}>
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
                  <p className="text-xs text-muted-foreground">{scenarioBlurb(s.scenario_type, s.description)}</p>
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

      {subEditOpen &&
        subEditKind &&
        typeof document !== "undefined" &&
        createPortal(
        <div
          className="fixed inset-0 z-[200] flex pointer-events-auto"
          role="dialog"
          aria-modal="true"
          aria-labelledby="subresource-edit-title"
        >
          <button
            type="button"
            className="absolute inset-0 z-0 bg-black/60 border-0 cursor-default"
            onClick={() => {
              if (!subEditBusy) dismissSubEdit();
            }}
            aria-label="关闭编辑"
          />
          <div className="relative z-10 ml-auto flex h-full w-full max-w-lg flex-col border-l border-emerald-500/35 bg-background shadow-2xl sm:max-w-xl animate-in slide-in-from-right-4 duration-200">
            <div className="shrink-0 border-b border-border bg-gradient-to-b from-emerald-500/5 to-transparent px-4 py-3.5">
              <h2 id="subresource-edit-title" className="text-sm font-semibold tracking-tight">
                {subEditKind === "role" && "编辑角色模板"}
                {subEditKind === "rule" && "编辑规则配置"}
                {subEditKind === "interaction" && "编辑互动模板"}
                {subEditKind === "graph" && "编辑图谱策略"}
                {subEditKind === "report" && "编辑报告模板"}
              </h2>
              <p className="text-[11px] text-muted-foreground font-mono mt-1 leading-snug break-all">
                {subEditKind === "rule" && "规则 id："}
                {subEditKind === "role" && "role_type："}
                {(subEditKind === "interaction" || subEditKind === "graph" || subEditKind === "report") && "编码（只读）："}
                {dCodeReadonly}
              </p>
            </div>

            <div className="flex-1 min-h-0 overflow-y-auto px-4 py-4 space-y-4">
              {subEditKind === "role" && (
                <>
                  <div className="space-y-2">
                    <Label htmlFor="subedit-display">显示名</Label>
                    <Input
                      id="subedit-display"
                      value={dDisplayName}
                      onChange={(e) => setDDisplayName(e.target.value)}
                      className="h-9"
                    />
                  </div>
                  <Separator />
                  <JsonKeyValueOrRawEditor
                    key={`${subEditId}-entity-rules`}
                    id="subedit-entity"
                    label="entity_match_rules"
                    description="与实体匹配相关的规则对象。日常改键值即可；复杂结构可切到 JSON。"
                    value={dEntityMatchRules}
                    onChange={setDEntityMatchRules}
                    rawMinRows={8}
                  />
                  <JsonKeyValueOrRawEditor
                    key={`${subEditId}-role-config`}
                    id="subedit-cfg-role"
                    label="config_json"
                    description="角色级扩展配置。键值适合简单项；与仿真强相关的嵌套建议用 JSON 精调。"
                    value={dConfigJson}
                    onChange={setDConfigJson}
                    rawMinRows={8}
                  />
                </>
              )}

              {subEditKind === "rule" && subEditId && (
                <JsonKeyValueOrRawEditor
                  key={`${subEditId}-rule-config`}
                  id="subedit-rule"
                  label="config_json"
                  description="单条规则配置。未添加任何键时等价于空对象；复杂内容请用 JSON 模式。"
                  value={dConfigJson}
                  onChange={setDConfigJson}
                  rawMinRows={16}
                />
              )}

              {(subEditKind === "interaction" || subEditKind === "graph" || subEditKind === "report") && (
                <>
                  <div className="space-y-2">
                    <Label htmlFor="subedit-disp-ix">显示名</Label>
                    <Input
                      id="subedit-disp-ix"
                      value={dDisplayName}
                      onChange={(e) => setDDisplayName(e.target.value)}
                      className="h-9"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>
                      {subEditKind === "interaction" && "template_code（只读）"}
                      {subEditKind === "graph" && "policy_code（只读）"}
                      {subEditKind === "report" && "template_code（只读）"}
                    </Label>
                    <Input readOnly className="h-9 font-mono text-xs bg-muted/50" value={dCodeReadonly} />
                  </div>
                  {subEditId && (
                    <JsonKeyValueOrRawEditor
                      key={`${subEditId}-${subEditKind}-config`}
                      id="subedit-cfg-ix"
                      label="config_json"
                      description="模板/策略的扩展配置；键值适合维护常用开关与参数。"
                      value={dConfigJson}
                      onChange={setDConfigJson}
                      rawMinRows={12}
                    />
                  )}
                </>
              )}
            </div>

            <div className="shrink-0 border-t border-border bg-card px-3 py-3 flex justify-end gap-2">
              <Button type="button" variant="outline" size="sm" onClick={dismissSubEdit} disabled={subEditBusy}>
                取消
              </Button>
              <Button
                type="button"
                size="sm"
                className="bg-emerald-600 hover:bg-emerald-700 text-white"
                onClick={() => void submitSubEdit()}
                disabled={subEditBusy}
              >
                {subEditBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                保存
              </Button>
            </div>
          </div>
        </div>
        , document.body
        )
        }
      </div>
    </div>
  );
}
