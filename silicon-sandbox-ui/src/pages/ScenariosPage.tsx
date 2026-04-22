import { useEffect, useState } from "react";
import { Layers, Plus, Loader2, Trash2, CheckCircle, Upload as PublishIcon } from "lucide-react";
import { api, type ScenarioItem } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";

const SCENARIO_TYPES = [
  { value: "case_reasoning", label: "案件推理" },
  { value: "social_opinion", label: "舆情推演" },
  { value: "custom", label: "自定义" },
];

function typeLabel(t: string) {
  return SCENARIO_TYPES.find((s) => s.value === t)?.label ?? t;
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

export default function ScenariosPage() {
  const [scenarios, setScenarios] = useState<ScenarioItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    scenario_type: "",
    display_name: "",
    description: "",
  });

  const load = () => {
    setLoading(true);
    api.listScenarios().then(setScenarios).catch(console.error).finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleCreate = async () => {
    if (!form.scenario_type.trim() || !form.display_name.trim()) return;
    await api.createScenario({
      scenario_type: form.scenario_type.trim(),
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
      const lines = r.field_errors.map((e) =>
        [e.field, e.message].filter(Boolean).join(": ") || JSON.stringify(e),
      );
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
    load();
  };

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold">场景管理</h1>
          <p className="text-sm text-muted-foreground mt-1">定义仿真场景的角色、规则、交互和报告模板</p>
        </div>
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
          {scenarios.map((s) => (
            <Card key={s.id}>
              <CardContent className="p-4 flex items-center gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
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
