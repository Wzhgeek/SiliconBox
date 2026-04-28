import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Button,
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Badge,
  Spinner,
  EmptyState,
  IconSymbol,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
  DialogTrigger,
  Input,
  Textarea,
  Label,
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
  useToast,
} from "@/components/ui";
import { PlaceholderAppBar } from "@/components/layout";
import { projects, scenarios, type ScenarioDefinition, type ProjectItem, ApiError } from "@/api";

export default function ProjectsPage() {
  const qc = useQueryClient();
  const { toast } = useToast();

  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: () => projects.listProjects(undefined, 100),
  });

  const scenariosQuery = useQuery({
    queryKey: ["scenarios", "enabled"],
    queryFn: () => scenarios.listScenarios(true),
  });

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    name: "",
    scenario_type: "",
    description: "",
  });

  const createMutation = useMutation({
    mutationFn: () =>
      projects.createProject({
        name: form.name.trim(),
        scenario_type: form.scenario_type,
        description: form.description.trim() || undefined,
      }),
    onSuccess: (project) => {
      toast({ title: "项目已创建", description: project.name, variant: "success" });
      setOpen(false);
      setForm({ name: "", scenario_type: "", description: "" });
      qc.invalidateQueries({ queryKey: ["projects"] });
    },
    onError: (err) => {
      toast({
        title: "创建失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      });
    },
  });

  const enabledScenarios: ScenarioDefinition[] = scenariosQuery.data ?? [];
  const projectsList: ProjectItem[] = projectsQuery.data ?? [];

  return (
    <>
      <PlaceholderAppBar title="Projects" />
      <div className="p-margin space-y-margin">
        <header className="flex justify-between items-end gap-stack-md">
          <div>
            <h1 className="font-h1 text-h1 text-on-surface tracking-tight">项目库</h1>
            <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
              基于已发布场景，从材料导入到仿真推演的全流程工作台。
            </p>
          </div>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button variant="primary" size="lg">
                <IconSymbol name="add" size={18} />
                新建项目
              </Button>
            </DialogTrigger>
            <DialogContent className="max-w-md">
              <DialogHeader>
                <DialogTitle>新建项目</DialogTitle>
                <DialogDescription>
                  请选择已启用的场景定义；后续将进入项目工作台执行抽取、Agent、仿真、报告等流程。
                </DialogDescription>
              </DialogHeader>
              <form
                className="space-y-stack-md"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!form.name.trim() || !form.scenario_type) return;
                  createMutation.mutate();
                }}
              >
                <div className="space-y-1">
                  <Label htmlFor="proj-name">项目名称</Label>
                  <Input
                    id="proj-name"
                    value={form.name}
                    onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                    placeholder="如：Alpha-Sim 主线推演 v1"
                    required
                    maxLength={120}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="proj-scenario">场景类型</Label>
                  <Select
                    value={form.scenario_type}
                    onValueChange={(v) => setForm((f) => ({ ...f, scenario_type: v }))}
                  >
                    <SelectTrigger id="proj-scenario">
                      <SelectValue placeholder={scenariosQuery.isLoading ? "加载中…" : "选择场景"} />
                    </SelectTrigger>
                    <SelectContent>
                      {enabledScenarios.map((s) => (
                        <SelectItem key={s.id} value={s.scenario_type}>
                          {s.name} <span className="text-outline ml-1">· {s.scenario_type}</span>
                        </SelectItem>
                      ))}
                      {enabledScenarios.length === 0 && !scenariosQuery.isLoading && (
                        <div className="px-3 py-2 text-[12px] text-outline">
                          暂无启用场景，请先到「Scenarios」配置并发布。
                        </div>
                      )}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="proj-desc">描述（可选）</Label>
                  <Textarea
                    id="proj-desc"
                    value={form.description}
                    onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                    rows={3}
                    maxLength={500}
                  />
                </div>
                <DialogFooter>
                  <Button type="button" variant="ghost" onClick={() => setOpen(false)}>
                    取消
                  </Button>
                  <Button
                    type="submit"
                    disabled={
                      !form.name.trim() || !form.scenario_type || createMutation.isPending
                    }
                  >
                    {createMutation.isPending ? <Spinner /> : "创建并进入"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        </header>

        {projectsQuery.isLoading ? (
          <Card>
            <CardContent>
              <Spinner label="加载项目列表…" />
            </CardContent>
          </Card>
        ) : projectsList.length === 0 ? (
          <Card>
            <CardContent>
              <EmptyState
                icon="folder_open"
                title="还没有项目"
                description="点击右上角「新建项目」开始第一次推演。"
                action={
                  <Button variant="primary" onClick={() => setOpen(true)}>
                    <IconSymbol name="add" size={18} />
                    新建项目
                  </Button>
                }
              />
            </CardContent>
          </Card>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter">
            {projectsList.map((p) => (
              <Link key={p.id} to={`/projects/${p.id}`} className="group block">
                <Card className="hover:border-primary/40 transition-colors h-full">
                  <CardHeader>
                    <div className="flex flex-col gap-1.5 min-w-0">
                      <CardTitle className="truncate group-hover:text-primary transition-colors">
                        {p.name}
                      </CardTitle>
                      <div className="flex items-center gap-2 text-[11px] text-outline font-data-mono">
                        <span>{p.code}</span>
                        <Badge variant="outline">{p.scenario_type}</Badge>
                      </div>
                    </div>
                    <IconSymbol
                      name="arrow_forward"
                      size={20}
                      className="text-outline group-hover:text-primary"
                    />
                  </CardHeader>
                  <CardContent>
                    <p className="font-body-sm text-body-sm text-on-surface-variant line-clamp-3 min-h-[3.6em]">
                      {p.description || "（无描述）"}
                    </p>
                    <div className="mt-stack-md pt-stack-sm border-t border-outline-variant/30 flex items-center justify-between text-[11px] text-outline font-data-mono">
                      <span>更新于 {new Date(p.updated_at).toLocaleString("zh-CN")}</span>
                      <Badge variant={p.status === "active" ? "success" : "outline"}>
                        {p.status}
                      </Badge>
                    </div>
                  </CardContent>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
