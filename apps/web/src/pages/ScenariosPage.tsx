import { useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Button,
  Badge,
  Input,
  Textarea,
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
  CodeBlock,
  JsonEditor,
  type JsonEditorHandle,
  useToast,
} from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";
import {
  scenarios as scenariosApi,
  ApiError,
  type ScenarioDefinition,
  type ScenarioCreateRequest,
  type ScenarioUpdateRequest,
  type ID,
} from "@/api";
import { cn } from "@/lib/utils";

/**
 * ScenariosPage（Phase 5c）— 24 个接口落地：
 *   - 场景主体：list / get / create / update / delete / validate / publish
 *   - 5 类子资源：roles / rules / interactions / graph-policies / report-templates
 *
 * 业务约定（notes 11.11）：
 *   - JSON 字段统一走 JsonEditor 解析校验
 *   - validate 通过后才能 publish
 *   - 已发布版本绑定历史 run，不应被任意修改
 */

type SubResourceKey = "roles" | "rules" | "interactions" | "graph-policies" | "report-templates";

const SUB_RESOURCES: Array<{
  key: SubResourceKey;
  label: string;
  icon: string;
  description: string;
  /** 主名称字段（不同子资源不一样） */
  nameField: string;
}> = [
  {
    key: "roles",
    label: "角色模板",
    icon: "groups",
    description: "决定实体如何映射为仿真角色（含 entity_match_rules）。",
    nameField: "role_type",
  },
  {
    key: "rules",
    label: "规则配置",
    icon: "rule",
    description: "场景级运行约束。",
    nameField: "rule_code",
  },
  {
    key: "interactions",
    label: "互动模板",
    icon: "forum",
    description: "影响 Agent 行动与交互生成。",
    nameField: "template_code",
  },
  {
    key: "graph-policies",
    label: "图谱策略",
    icon: "schema",
    description: "影响场景相关图谱结构与策略。",
    nameField: "policy_code",
  },
  {
    key: "report-templates",
    label: "报告模板",
    icon: "description",
    description: "影响报告结构和输出字段。",
    nameField: "template_code",
  },
];

/** 子资源记录的通用形态（不同子资源字段差异通过 nameField 收敛） */
type GenericSubRecord = Record<string, unknown> & { id: ID };

/** 子资源 API 通用签名（统一返回 unknown，避免联合类型推断冲突） */
interface GenericSubApi {
  list: (scenarioId: ID) => Promise<GenericSubRecord[]>;
  create: (scenarioId: ID, payload: Record<string, unknown>) => Promise<GenericSubRecord>;
  update: (
    scenarioId: ID,
    id: ID,
    payload: Record<string, unknown>,
  ) => Promise<GenericSubRecord>;
  delete: (scenarioId: ID, id: ID) => Promise<{ id?: string; status: string }>;
}

/** 子资源 API 派发表（强转为通用签名，业务字段差异由 nameField 派生） */
const subApi: Record<SubResourceKey, GenericSubApi> = {
  roles: {
    list: scenariosApi.listRoles,
    create: scenariosApi.createRole,
    update: scenariosApi.updateRole,
    delete: scenariosApi.deleteRole,
  },
  rules: {
    list: scenariosApi.listRules,
    create: scenariosApi.createRule,
    update: scenariosApi.updateRule,
    delete: scenariosApi.deleteRule,
  },
  interactions: {
    list: scenariosApi.listInteractions,
    create: scenariosApi.createInteraction,
    update: scenariosApi.updateInteraction,
    delete: scenariosApi.deleteInteraction,
  },
  "graph-policies": {
    list: scenariosApi.listGraphPolicies,
    create: scenariosApi.createGraphPolicy,
    update: scenariosApi.updateGraphPolicy,
    delete: scenariosApi.deleteGraphPolicy,
  },
  "report-templates": {
    list: scenariosApi.listReportTemplates,
    create: scenariosApi.createReportTemplate,
    update: scenariosApi.updateReportTemplate,
    delete: scenariosApi.deleteReportTemplate,
  },
} as unknown as Record<SubResourceKey, GenericSubApi>;

export default function ScenariosPage() {
  const qc = useQueryClient();
  const { toast } = useToast();
  const [selected, setSelected] = useState<ScenarioDefinition | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [showEdit, setShowEdit] = useState(false);
  const [validateResult, setValidateResult] = useState<{
    ok: boolean;
    field_errors?: Record<string, string[]>;
    message?: string;
  } | null>(null);

  const listQuery = useQuery({
    queryKey: ["scenarios"],
    queryFn: () => scenariosApi.listScenarios(false),
  });

  const detailQuery = useQuery({
    queryKey: ["scenarios", selected?.id, "detail"],
    queryFn: () => scenariosApi.getScenario(selected!.id),
    enabled: !!selected,
  });

  const validateMutation = useMutation({
    mutationFn: () => scenariosApi.validateScenario(selected!.id),
    onSuccess: (res) => {
      setValidateResult({
        ok: res.ok,
        field_errors: res.field_errors,
        message: res.message,
      });
      toast({
        title: res.ok ? "校验通过" : "校验失败",
        description: res.message,
        variant: res.ok ? "success" : "warning",
      });
    },
    onError: (e) => toastErr(toast, "校验失败", e),
  });

  const publishMutation = useMutation({
    mutationFn: () => scenariosApi.publishScenario(selected!.id),
    onSuccess: (res) => {
      toast({
        title: "已发布",
        description: `version_no=${res.version_no}`,
        variant: "success",
      });
      qc.invalidateQueries({ queryKey: ["scenarios"] });
      qc.invalidateQueries({ queryKey: ["scenarios", selected?.id, "detail"] });
    },
    onError: (e) => toastErr(toast, "发布失败", e),
  });

  const deleteMutation = useMutation({
    mutationFn: () => scenariosApi.deleteScenario(selected!.id),
    onSuccess: () => {
      toast({ title: "已删除", variant: "success" });
      setSelected(null);
      qc.invalidateQueries({ queryKey: ["scenarios"] });
    },
    onError: (e) => toastErr(toast, "删除失败", e),
  });

  const list = listQuery.data ?? [];

  return (
    <>
      <PlaceholderAppBar title="Scenarios" />
      <div className="p-margin space-y-margin">
        <header className="flex items-end justify-between gap-stack-md">
          <div>
            <h1 className="font-h1 text-h1 text-on-surface tracking-tight">场景控制面</h1>
            <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
              场景定义 + 5 类子资源（角色 / 规则 / 互动 / 图谱策略 / 报告模板）+ validate / publish。
            </p>
          </div>
          <Button variant="primary" onClick={() => setShowCreate(true)}>
            <IconSymbol name="add" size={16} />
            新建场景
          </Button>
        </header>

        <div className="grid grid-cols-12 gap-gutter">
          {/* 左：场景列表 */}
          <Card className="col-span-12 lg:col-span-4 max-h-[calc(100vh-260px)] flex flex-col">
            <CardHeader>
              <CardTitle>
                <IconSymbol name="view_quilt" size={18} className="text-primary" />
                场景 · {list.length}
              </CardTitle>
              <Button variant="ghost" size="sm" onClick={() => listQuery.refetch()}>
                <IconSymbol name="refresh" size={14} />
              </Button>
            </CardHeader>
            <CardContent className="flex-1 overflow-y-auto">
              {listQuery.isLoading ? (
                <Spinner />
              ) : list.length === 0 ? (
                <EmptyState
                  icon="view_quilt"
                  title="尚未创建场景"
                  description="新建首个场景，配置子资源后发布即可被项目引用。"
                />
              ) : (
                <ul className="space-y-1.5">
                  {list.map((s) => (
                    <li key={s.id}>
                      <button
                        type="button"
                        onClick={() => {
                          setSelected(s);
                          setValidateResult(null);
                        }}
                        className={cn(
                          "w-full text-left p-stack-sm rounded border transition-colors",
                          selected?.id === s.id
                            ? "border-primary/60 bg-primary/10"
                            : "border-outline-variant/30 hover:bg-surface-container-high/40",
                        )}
                      >
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-h2 text-body-md text-on-surface truncate flex-1 min-w-0">
                            {s.name}
                          </span>
                          <Badge variant={s.enabled ? "success" : "outline"}>
                            {s.enabled ? "on" : "off"}
                          </Badge>
                          <Badge
                            variant={
                              s.status === "published" ? "primary" : "outline"
                            }
                          >
                            {s.status}
                          </Badge>
                        </div>
                        <div className="flex items-center gap-2 mt-1 font-data-mono text-[11px] text-outline">
                          <span>{s.scenario_type}</span>
                          <span>·</span>
                          <span>v{s.version_no}</span>
                        </div>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          {/* 右：选中场景详情 + 子资源 */}
          <div className="col-span-12 lg:col-span-8 space-y-margin">
            {!selected ? (
              <Card>
                <CardContent>
                  <EmptyState
                    icon="touch_app"
                    title="请在左侧选择一个场景"
                    description="然后即可查看 / 编辑 / 校验 / 发布该场景及其 5 类子资源。"
                  />
                </CardContent>
              </Card>
            ) : detailQuery.isLoading ? (
              <Card>
                <CardContent>
                  <Spinner label="加载场景详情…" />
                </CardContent>
              </Card>
            ) : (
              <>
                <Card>
                  <CardHeader>
                    <CardTitle>
                      <IconSymbol name="info" size={18} className="text-primary" />
                      {detailQuery.data?.name ?? selected.name}
                    </CardTitle>
                    <div className="flex items-center gap-stack-sm">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => validateMutation.mutate()}
                        disabled={validateMutation.isPending}
                      >
                        <IconSymbol name="check_circle" size={14} />
                        Validate
                      </Button>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => {
                          if (window.confirm("发布当前场景版本？已运行的 run 不受影响。")) {
                            publishMutation.mutate();
                          }
                        }}
                        disabled={publishMutation.isPending}
                      >
                        <IconSymbol name="rocket_launch" size={14} />
                        Publish
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setShowEdit(true)}
                      >
                        <IconSymbol name="edit" size={14} />
                        编辑
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-error hover:bg-error-container/30"
                        onClick={() => {
                          if (window.confirm(`删除场景「${selected.name}」？`)) {
                            deleteMutation.mutate();
                          }
                        }}
                      >
                        <IconSymbol name="delete" size={14} />
                      </Button>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-stack-md font-body-sm text-body-sm">
                      <KV label="scenario_type" value={selected.scenario_type} mono />
                      <KV label="version" value={`v${selected.version_no}`} mono />
                      <KV label="status" value={selected.status} />
                      <KV label="enabled" value={String(selected.enabled)} />
                    </div>
                    {selected.description && (
                      <p className="mt-stack-sm font-body-sm text-body-sm text-on-surface-variant">
                        {selected.description}
                      </p>
                    )}
                    {validateResult && (
                      <div
                        className={cn(
                          "mt-stack-md p-stack-sm rounded border",
                          validateResult.ok
                            ? "border-secondary/40 bg-secondary-container/10"
                            : "border-error/40 bg-error-container/10",
                        )}
                      >
                        <div className="flex items-center gap-1.5">
                          <IconSymbol
                            name={validateResult.ok ? "check_circle" : "error"}
                            size={16}
                            className={validateResult.ok ? "text-secondary-fixed" : "text-error"}
                          />
                          <span className="font-h2 text-body-sm">
                            {validateResult.ok ? "校验通过" : "校验失败"}
                          </span>
                        </div>
                        {validateResult.message && (
                          <p className="mt-1 font-body-sm text-[12px] text-on-surface-variant">
                            {validateResult.message}
                          </p>
                        )}
                        {validateResult.field_errors && (
                          <CodeBlock language="json" className="mt-2 text-[11px] max-h-48">
                            {JSON.stringify(validateResult.field_errors, null, 2)}
                          </CodeBlock>
                        )}
                      </div>
                    )}
                    {detailQuery.data?.config_json && (
                      <details className="mt-stack-md">
                        <summary className="cursor-pointer font-label-caps text-[11px] text-outline">
                          config_json
                        </summary>
                        <CodeBlock language="json" className="mt-1 text-[11px] max-h-72">
                          {JSON.stringify(detailQuery.data.config_json, null, 2)}
                        </CodeBlock>
                      </details>
                    )}
                  </CardContent>
                </Card>

                {/* 5 子资源 Tabs */}
                <Tabs defaultValue="roles">
                  <TabsList className="overflow-x-auto">
                    {SUB_RESOURCES.map((r) => (
                      <TabsTrigger key={r.key} value={r.key}>
                        <IconSymbol name={r.icon} size={14} className="mr-1" />
                        {r.label}
                      </TabsTrigger>
                    ))}
                  </TabsList>
                  {SUB_RESOURCES.map((r) => (
                    <TabsContent key={r.key} value={r.key}>
                      <SubResourcePanel scenarioId={selected.id} kind={r} />
                    </TabsContent>
                  ))}
                </Tabs>
              </>
            )}
          </div>
        </div>
      </div>

      <ScenarioEditDialog
        open={showCreate}
        onOpenChange={setShowCreate}
        mode="create"
        onDone={() => {
          setShowCreate(false);
          qc.invalidateQueries({ queryKey: ["scenarios"] });
        }}
      />
      <ScenarioEditDialog
        open={showEdit}
        onOpenChange={setShowEdit}
        mode="edit"
        scenario={detailQuery.data ?? selected ?? undefined}
        onDone={() => {
          setShowEdit(false);
          qc.invalidateQueries({ queryKey: ["scenarios"] });
          qc.invalidateQueries({ queryKey: ["scenarios", selected?.id, "detail"] });
        }}
      />
    </>
  );
}

/* ============ ScenarioEditDialog ============ */

function ScenarioEditDialog({
  open,
  onOpenChange,
  mode,
  scenario,
  onDone,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  mode: "create" | "edit";
  scenario?: ScenarioDefinition;
  onDone: () => void;
}) {
  const { toast } = useToast();
  const [scenarioType, setScenarioType] = useState(scenario?.scenario_type ?? "");
  const [name, setName] = useState(scenario?.name ?? "");
  const [description, setDescription] = useState(scenario?.description ?? "");
  const [enabled, setEnabled] = useState(scenario?.enabled ?? true);
  const [configText, setConfigText] = useState(
    scenario?.config_json ? JSON.stringify(scenario.config_json, null, 2) : "",
  );
  const configHandle = useRef<JsonEditorHandle | null>(null);

  useMemo(() => {
    if (open) {
      setScenarioType(scenario?.scenario_type ?? "");
      setName(scenario?.name ?? "");
      setDescription(scenario?.description ?? "");
      setEnabled(scenario?.enabled ?? true);
      setConfigText(
        scenario?.config_json ? JSON.stringify(scenario.config_json, null, 2) : "",
      );
    }
  }, [open, scenario]);

  const mutation = useMutation({
    mutationFn: () => {
      let configJson: Record<string, unknown> | undefined;
      try {
        const parsed = configHandle.current?.parse();
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
          configJson = parsed as Record<string, unknown>;
        }
      } catch (err) {
        throw new Error(`config_json: ${(err as Error).message}`);
      }
      if (mode === "create") {
        const payload: ScenarioCreateRequest = {
          scenario_type: scenarioType.trim(),
          name: name.trim(),
          description: description.trim() || undefined,
          enabled,
          config_json: configJson,
        };
        return scenariosApi.createScenario(payload);
      } else {
        if (!scenario) throw new Error("no scenario");
        const payload: ScenarioUpdateRequest = {
          name: name.trim(),
          description: description.trim() || undefined,
          enabled,
          config_json: configJson,
        };
        return scenariosApi.updateScenario(scenario.id, payload);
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
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="view_quilt" size={18} className="mr-1.5 align-middle" />
            {mode === "create" ? "新建场景" : "编辑场景"}
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-stack-md max-h-[60vh] overflow-y-auto pr-1">
          <div className="grid grid-cols-2 gap-stack-md">
            <div className="space-y-1">
              <Label>scenario_type（唯一）</Label>
              <Input
                value={scenarioType}
                onChange={(e) => setScenarioType(e.target.value)}
                disabled={mode === "edit"}
                placeholder="如：case_reasoning / social_opinion"
              />
            </div>
            <div className="space-y-1">
              <Label>名称</Label>
              <Input value={name} onChange={(e) => setName(e.target.value)} />
            </div>
          </div>
          <div className="space-y-1">
            <Label>描述</Label>
            <Textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
            />
          </div>
          <div className="flex items-center gap-2">
            <Switch checked={enabled} onCheckedChange={setEnabled} id="sc-enabled" />
            <Label htmlFor="sc-enabled" className="cursor-pointer">
              启用（项目创建时可见）
            </Label>
          </div>
          <div className="space-y-1">
            <Label>config_json</Label>
            <JsonEditor
              ref={configHandle}
              value={configText}
              onChange={setConfigText}
              rows={10}
              placeholder='{"some_setting": true}'
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button
            onClick={() => mutation.mutate()}
            disabled={
              !name.trim() || (mode === "create" && !scenarioType.trim()) || mutation.isPending
            }
          >
            {mutation.isPending ? <Spinner /> : "保存"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ SubResourcePanel ============ */

function SubResourcePanel({
  scenarioId,
  kind,
}: {
  scenarioId: ID;
  kind: (typeof SUB_RESOURCES)[number];
}) {
  const qc = useQueryClient();
  const { toast } = useToast();
  const api = subApi[kind.key];
  const [showEdit, setShowEdit] = useState(false);
  const [editTarget, setEditTarget] = useState<GenericSubRecord | null>(null);

  const query = useQuery({
    queryKey: ["scenarios", scenarioId, kind.key],
    queryFn: () => api.list(scenarioId),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: ID) => api.delete(scenarioId, id),
    onSuccess: () => {
      toast({ title: "已删除", variant: "success" });
      qc.invalidateQueries({ queryKey: ["scenarios", scenarioId, kind.key] });
    },
    onError: (e) => toastErr(toast, "删除失败", e),
  });

  const items = query.data ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <IconSymbol name={kind.icon} size={18} className="text-primary" />
          {kind.label} · {items.length}
        </CardTitle>
        <Button
          variant="primary"
          size="sm"
          onClick={() => {
            setEditTarget(null);
            setShowEdit(true);
          }}
        >
          <IconSymbol name="add" size={14} />
          新增
        </Button>
      </CardHeader>
      <CardContent>
        <p className="font-body-sm text-[12px] text-outline mb-stack-sm">{kind.description}</p>
        {query.isLoading ? (
          <Spinner />
        ) : items.length === 0 ? (
          <EmptyState
            icon={kind.icon}
            title={`尚无${kind.label}`}
            description="新增第一条配置；可使用 JSON 编辑器编辑详细 config。"
          />
        ) : (
          <ul className="space-y-1.5">
            {items.map((it) => {
              const enabled = (it.enabled as boolean | undefined) ?? true;
              const name = String(it[kind.nameField] ?? "(未命名)");
              const description =
                (it.description as string | undefined) ??
                (it.display_name as string | undefined) ??
                "";
              return (
                <li
                  key={it.id}
                  className="flex items-start gap-stack-sm p-stack-sm rounded border border-outline-variant/30 bg-surface-container/40"
                >
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge variant="primary">{name}</Badge>
                      <Badge variant={enabled ? "success" : "outline"}>
                        {enabled ? "on" : "off"}
                      </Badge>
                      {it.position != null && (
                        <Badge variant="outline">#{String(it.position)}</Badge>
                      )}
                    </div>
                    {description && (
                      <p className="font-body-sm text-[12px] text-on-surface-variant mt-1 line-clamp-2">
                        {description}
                      </p>
                    )}
                  </div>
                  <div className="inline-flex items-center gap-1">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setEditTarget(it);
                        setShowEdit(true);
                      }}
                      title="编辑"
                    >
                      <IconSymbol name="edit" size={14} />
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      className="text-error hover:bg-error-container/30"
                      onClick={() => {
                        if (window.confirm(`删除「${name}」？`)) {
                          deleteMutation.mutate(it.id);
                        }
                      }}
                      title="删除"
                    >
                      <IconSymbol name="delete" size={14} />
                    </Button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
      <SubResourceEditDialog
        open={showEdit}
        onOpenChange={setShowEdit}
        scenarioId={scenarioId}
        kind={kind}
        item={editTarget ?? undefined}
        onDone={() => {
          setShowEdit(false);
          setEditTarget(null);
          qc.invalidateQueries({ queryKey: ["scenarios", scenarioId, kind.key] });
        }}
      />
    </Card>
  );
}

function SubResourceEditDialog({
  open,
  onOpenChange,
  scenarioId,
  kind,
  item,
  onDone,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  scenarioId: ID;
  kind: (typeof SUB_RESOURCES)[number];
  item?: GenericSubRecord;
  onDone: () => void;
}) {
  const { toast } = useToast();
  const isEdit = !!item;
  const [name, setName] = useState(String(item?.[kind.nameField] ?? ""));
  const [description, setDescription] = useState(String(item?.description ?? ""));
  const [enabled, setEnabled] = useState((item?.enabled as boolean | undefined) ?? true);
  const [configText, setConfigText] = useState(
    item?.config_json ? JSON.stringify(item.config_json, null, 2) : "",
  );
  const [matchRulesText, setMatchRulesText] = useState(
    item?.entity_match_rules ? JSON.stringify(item.entity_match_rules, null, 2) : "",
  );
  const configHandle = useRef<JsonEditorHandle | null>(null);
  const matchRulesHandle = useRef<JsonEditorHandle | null>(null);

  // dialog 打开时同步表单
  useMemo(() => {
    if (open) {
      setName(String(item?.[kind.nameField] ?? ""));
      setDescription(String(item?.description ?? ""));
      setEnabled((item?.enabled as boolean | undefined) ?? true);
      setConfigText(item?.config_json ? JSON.stringify(item.config_json, null, 2) : "");
      setMatchRulesText(
        item?.entity_match_rules ? JSON.stringify(item.entity_match_rules, null, 2) : "",
      );
    }
  }, [open, item, kind.nameField]);

  const showMatchRules = kind.key === "roles";

  const api = subApi[kind.key];

  const mutation = useMutation({
    mutationFn: () => {
      let configJson: unknown;
      try {
        configJson = configHandle.current?.parse();
      } catch (err) {
        throw new Error(`config_json: ${(err as Error).message}`);
      }
      let entityMatchRules: unknown;
      if (showMatchRules) {
        try {
          entityMatchRules = matchRulesHandle.current?.parse();
        } catch (err) {
          throw new Error(`entity_match_rules: ${(err as Error).message}`);
        }
      }

      const payload: Record<string, unknown> = {
        [kind.nameField]: name.trim(),
        description: description.trim() || undefined,
        enabled,
      };
      if (configJson !== undefined) payload.config_json = configJson;
      if (showMatchRules && entityMatchRules !== undefined)
        payload.entity_match_rules = entityMatchRules;

      if (isEdit) {
        return api.update(scenarioId, item!.id, payload);
      } else {
        return api.create(scenarioId, payload);
      }
    },
    onSuccess: () => {
      toast({ title: isEdit ? "已保存" : "已创建", variant: "success" });
      onDone();
    },
    onError: (e) => toastErr(toast, "保存失败", e),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name={kind.icon} size={18} className="mr-1.5 align-middle" />
            {isEdit ? `编辑${kind.label}` : `新增${kind.label}`}
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-stack-md max-h-[60vh] overflow-y-auto pr-1">
          <div className="space-y-1">
            <Label>{kind.nameField}</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} disabled={isEdit} />
          </div>
          <div className="space-y-1">
            <Label>描述</Label>
            <Textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
            />
          </div>
          <div className="flex items-center gap-2">
            <Switch checked={enabled} onCheckedChange={setEnabled} id="sub-enabled" />
            <Label htmlFor="sub-enabled" className="cursor-pointer">
              启用
            </Label>
          </div>
          {showMatchRules && (
            <div className="space-y-1">
              <Label>entity_match_rules</Label>
              <JsonEditor
                ref={matchRulesHandle}
                value={matchRulesText}
                onChange={setMatchRulesText}
                rows={6}
                placeholder='{"entity_type": "person"}'
              />
            </div>
          )}
          <div className="space-y-1">
            <Label>config_json</Label>
            <JsonEditor
              ref={configHandle}
              value={configText}
              onChange={setConfigText}
              rows={8}
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button onClick={() => mutation.mutate()} disabled={!name.trim() || mutation.isPending}>
            {mutation.isPending ? <Spinner /> : "保存"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/* ============ helpers ============ */

function KV({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div>
      <div className="font-label-caps text-label-caps text-outline">{label}</div>
      <div
        className={cn(
          "text-on-surface break-all",
          mono ? "font-data-mono text-[12px]" : "text-body-sm",
        )}
      >
        {value}
      </div>
    </div>
  );
}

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
