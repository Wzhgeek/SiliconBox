import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Briefcase, Loader2, Trash2 } from "lucide-react";
import { api, type Project } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";

const SCENARIO_TYPES = [
  { value: "case_reasoning", label: "案件推理" },
  { value: "social_opinion", label: "舆情推演" },
  { value: "custom", label: "自定义" },
];

export default function ProjectsPage() {
  const nav = useNavigate();
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", scenario_type: "case_reasoning", description: "" });

  const load = () => {
    setLoading(true);
    api.listProjects().then(setProjects).catch(console.error).finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleCreate = async () => {
    if (!form.name) return;
    await api.createProject(form);
    setOpen(false);
    setForm({ name: "", scenario_type: "case_reasoning", description: "" });
    load();
  };

  const handleDelete = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (!confirm("确认删除？")) return;
    await api.deleteProject(id);
    load();
  };

  const typeLabel = (t: string) => SCENARIO_TYPES.find((s) => s.value === t)?.label ?? t;

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold">项目列表</h1>
          <p className="text-sm text-muted-foreground mt-1">管理你的仿真推演项目</p>
        </div>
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
                  {SCENARIO_TYPES.map((t) => (
                    <SelectItem key={t.value} value={t.value}>{t.label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Input
                placeholder="项目描述（可选）"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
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
      ) : projects.length === 0 ? (
        <div className="text-center py-20 text-muted-foreground">
          <Briefcase className="w-12 h-12 mx-auto mb-3 opacity-30" />
          <p>暂无项目，点击右上角新建</p>
        </div>
      ) : (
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
      )}
    </div>
  );
}
