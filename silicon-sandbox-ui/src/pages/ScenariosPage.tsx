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

export default function ScenariosPage() {
  const [scenarios, setScenarios] = useState<ScenarioItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ scenario_code: "", name: "", scenario_type: "case_reasoning", description: "" });

  const load = () => {
    setLoading(true);
    api.listScenarios().then(setScenarios).catch(console.error).finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleCreate = async () => {
    if (!form.scenario_code || !form.name) return;
    await api.createScenario(form);
    setOpen(false);
    setForm({ scenario_code: "", name: "", scenario_type: "case_reasoning", description: "" });
    load();
  };

  const handleValidate = async (id: string) => {
    try {
      const r = await api.validateScenario(id);
      alert(r.valid ? "验证通过" : `验证失败:\n${r.errors.join("\n")}`);
    } catch (e) { alert(String(e)); }
  };

  const handlePublish = async (id: string) => {
    try {
      await api.publishScenario(id);
      load();
    } catch (e) { alert(String(e)); }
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
            <DialogHeader><DialogTitle>创建新场景</DialogTitle></DialogHeader>
            <div className="space-y-4 pt-2">
              <Input placeholder="场景编码（英文）" value={form.scenario_code} onChange={(e) => setForm({ ...form, scenario_code: e.target.value })} />
              <Input placeholder="场景名称" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              <Select value={form.scenario_type} onValueChange={(v) => setForm({ ...form, scenario_type: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="case_reasoning">案件推理</SelectItem>
                  <SelectItem value="social_opinion">舆情推演</SelectItem>
                  <SelectItem value="custom">自定义</SelectItem>
                </SelectContent>
              </Select>
              <Input placeholder="描述（可选）" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              <Button onClick={handleCreate} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">创建</Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {loading ? (
        <div className="flex justify-center py-20"><Loader2 className="w-6 h-6 animate-spin text-emerald-500" /></div>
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
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-medium">{s.name}</span>
                    <Badge variant="outline" className="text-[10px] font-mono">{s.scenario_code}</Badge>
                    <Badge variant={s.status === "published" ? "default" : "secondary"} className="text-[10px]">{s.status}</Badge>
                    <span className="text-[10px] text-muted-foreground font-mono">v{s.version}</span>
                  </div>
                  {s.description && <p className="text-xs text-muted-foreground">{s.description}</p>}
                  <div className="text-[10px] text-muted-foreground mt-1 font-mono">{formatDate(s.updated_at)}</div>
                </div>
                <div className="flex items-center gap-1">
                  <Button variant="ghost" size="icon" className="h-7 w-7" title="验证" onClick={() => handleValidate(s.id)}>
                    <CheckCircle className="w-3.5 h-3.5" />
                  </Button>
                  <Button variant="ghost" size="icon" className="h-7 w-7" title="发布" onClick={() => handlePublish(s.id)}>
                    <PublishIcon className="w-3.5 h-3.5" />
                  </Button>
                  <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground hover:text-destructive" title="删除" onClick={() => handleDelete(s.id)}>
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
