import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Briefcase, Loader2, Trash2 } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { confirm as confirmDialog } from "@/lib/confirm";
import { toastApiError } from "@/lib/errors";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";

export default function ProjectsPage() {
  const nav = useNavigate();
  const queryClient = useQueryClient();
  const { data: projects = [], isLoading } = useQuery({
    queryKey: ["projects"],
    queryFn: () => api.listProjects(),
  });
  const { data: scenarios = [] } = useQuery({
    queryKey: ["scenarios"],
    queryFn: () => api.listScenarios(),
  });
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>([]);
  const [batchDeleting, setBatchDeleting] = useState(false);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", scenario_type: "", description: "" });

  const scenarioOptions = scenarios
    .filter((item) => item.enabled)
    .map((item) => ({ value: item.scenario_type, label: item.display_name || item.scenario_type }));

  useEffect(() => {
    if (!scenarioOptions.length) return;
    if (!scenarioOptions.some((item) => item.value === form.scenario_type)) {
      setForm((prev) => ({ ...prev, scenario_type: scenarioOptions[0].value }));
    }
  }, [scenarioOptions, form.scenario_type]);

  const handleCreate = async () => {
    if (!form.name || !form.scenario_type) return;
    await api.createProject(form);
    setOpen(false);
    setForm((prev) => ({ name: "", scenario_type: prev.scenario_type, description: "" }));
    queryClient.invalidateQueries({ queryKey: ["projects"] });
  };

  const handleDelete = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    const project = projects.find((p) => p.id === id);
    const ok = await confirmDialog({
      title: "确认删除项目？",
      description: project ? `将删除项目「${project.name}」及其关联的所有材料、图谱、角色、仿真历史与报告。删除后无法恢复。` : "删除后无法恢复。",
      danger: true,
      confirmText: "删除项目",
    });
    if (!ok) return;
    try {
      await api.deleteProject(id);
      setSelectedProjectIds((prev) => prev.filter((item) => item !== id));
      queryClient.invalidateQueries({ queryKey: ["projects"] });
    } catch (err) {
      toastApiError(err, "删除项目失败");
    }
  };

  const allSelected = projects.length > 0 && projects.every((p) => selectedProjectIds.includes(p.id));

  const toggleSelectAll = (checked: boolean) => {
    if (checked) {
      setSelectedProjectIds(projects.map((p) => p.id));
    } else {
      setSelectedProjectIds([]);
    }
  };

  const toggleSelectOne = (projectId: string, checked: boolean) => {
    setSelectedProjectIds((prev) => {
      if (checked) return Array.from(new Set([...prev, projectId]));
      return prev.filter((id) => id !== projectId);
    });
  };

  const handleBatchDelete = async () => {
    if (selectedProjectIds.length === 0) return;
    const affectedNames = selectedProjectIds
      .map((id) => projects.find((p) => p.id === id)?.name)
      .filter((x): x is string => Boolean(x));
    const ok = await confirmDialog({
      title: `确认批量删除 ${selectedProjectIds.length} 个项目？`,
      description: "所选项目及其材料、图谱、角色、仿真历史与报告将全部删除，无法恢复。",
      affectedItems: affectedNames.length > 0 ? affectedNames : undefined,
      danger: true,
      confirmText: `确认删除 ${selectedProjectIds.length} 个`,
      requireText: selectedProjectIds.length >= 3 ? "DELETE" : undefined,
    });
    if (!ok) return;
    setBatchDeleting(true);
    try {
      for (const id of selectedProjectIds) {
        await api.deleteProject(id);
      }
      setSelectedProjectIds([]);
      queryClient.invalidateQueries({ queryKey: ["projects"] });
    } catch (err) {
      toastApiError(err, "批量删除失败");
    } finally {
      setBatchDeleting(false);
    }
  };

  const typeLabel = (t: string) => scenarios.find((s) => s.scenario_type === t)?.display_name ?? t;

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold">项目列表</h1>
          <p className="text-sm text-muted-foreground mt-1">管理你的仿真推演项目</p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={selectedProjectIds.length === 0 || batchDeleting}
            onClick={() => { void handleBatchDelete(); }}
          >
            {batchDeleting ? <Loader2 className="w-4 h-4 mr-1.5 animate-spin" /> : <Trash2 className="w-4 h-4 mr-1.5" />}
            批量删除{selectedProjectIds.length > 0 ? `（${selectedProjectIds.length}）` : ""}
          </Button>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700 text-white">
                <Plus className="w-4 h-4 mr-1.5" /> 新建项目
              </Button>
            </DialogTrigger>
            <DialogContent>
            <DialogHeader><DialogTitle>创建新项目</DialogTitle></DialogHeader>
            <div className="space-y-4 pt-2">
              <Input
                placeholder="项目名称"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
              <Select value={form.scenario_type} onValueChange={(v) => setForm({ ...form, scenario_type: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {scenarioOptions.map((t) => (
                    <SelectItem key={t.value} value={t.value}>{t.label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {!scenarioOptions.length ? (
                <p className="text-xs text-destructive">暂无可用场景，请先在“场景管理”中启用至少一个场景。</p>
              ) : null}
              <Input
                placeholder="项目描述（可选）"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
              <Button
                onClick={handleCreate}
                disabled={!form.name || !form.scenario_type}
                className="w-full bg-emerald-600 hover:bg-emerald-700 text-white"
              >
                创建
              </Button>
            </div>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-20">
          <Loader2 className="w-6 h-6 animate-spin text-emerald-500" />
        </div>
      ) : projects.length === 0 ? (
        <div className="text-center py-20 text-muted-foreground">
          <Briefcase className="w-12 h-12 mx-auto mb-3 opacity-30" />
          <p>暂无项目，点击右上角新建</p>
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
            全选项目
          </label>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {projects.map((p) => (
            <Card
              key={p.id}
              className="cursor-pointer hover:border-emerald-500/30 transition-colors group"
              onClick={() => nav(`/projects/${p.id}`)}
            >
              <CardContent className="p-4">
                <div className="flex items-start justify-between">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      <input
                        type="checkbox"
                        checked={selectedProjectIds.includes(p.id)}
                        onClick={(e) => e.stopPropagation()}
                        onChange={(e) => toggleSelectOne(p.id, e.target.checked)}
                        className="h-3.5 w-3.5 rounded border-border bg-background"
                        title="加入批量删除"
                      />
                      <span className="font-medium truncate">{p.name}</span>
                      <Badge variant="secondary" className="text-[10px] shrink-0">
                        {typeLabel(p.scenario_type)}
                      </Badge>
                    </div>
                    {p.description && (
                      <p className="text-xs text-muted-foreground line-clamp-1">{p.description}</p>
                    )}
                    <div className="flex items-center gap-3 mt-2 text-[11px] text-muted-foreground font-mono">
                      <span>{p.status}</span>
                      <span>{formatDate(p.created_at)}</span>
                    </div>
                  </div>
                  <Button
                    variant="ghost" size="icon"
                    className="opacity-0 group-hover:opacity-100 shrink-0 h-7 w-7 text-muted-foreground hover:text-destructive"
                    onClick={(e) => handleDelete(e, p.id)}
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
          </div>
        </div>
      )}
    </div>
  );
}
