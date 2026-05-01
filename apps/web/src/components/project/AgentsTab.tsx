import type { Dispatch, SetStateAction } from "react";
import { Bot, Play, Loader2, Users } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { AgentItem, LLMMode } from "@/lib/api";
import type { StepKey, StepState } from "./constants";
import { MODE_OPTIONS } from "./constants";
import type { AgentFormState } from "@/hooks/useProjectDetail";

interface AgentsTabProps {
  agents: AgentItem[];
  entityNameById: Record<string, string>;
  steps: Record<StepKey, StepState>;
  simNarrative: string;
  simRoundsInput: string;
  simMode: LLMMode;
  reportMode: LLMMode;
  selectedAgentId: string | null;
  agentForm: AgentFormState;
  agentSaving: boolean;
  onSetSimNarrative: (v: string) => void;
  onSetSimRoundsInput: (v: string) => void;
  onSetSimMode: (v: LLMMode) => void;
  onSetSelectedAgentId: (v: string | null) => void;
  onSetAgentForm: Dispatch<SetStateAction<AgentFormState>>;
  onSetActiveTab: (v: string) => void;
  onSimulate: () => Promise<void>;
  onSaveAgentConfig: () => Promise<void>;
  onRefreshSimulations: () => Promise<void>;
}

export function AgentsTab({
  agents, entityNameById, steps, simNarrative, simRoundsInput, simMode, reportMode,
  selectedAgentId, agentForm, agentSaving,
  onSetSimNarrative, onSetSimRoundsInput, onSetSimMode,
  onSetSelectedAgentId, onSetAgentForm, onSetActiveTab,
  onSimulate, onSaveAgentConfig, onRefreshSimulations,
}: AgentsTabProps) {
  const selectedAgent = agents.find((a) => String(a.id) === String(selectedAgentId)) ?? null;

  return (
    <>
      <div className="flex items-start justify-between gap-3 mb-4">
        <div>
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <Bot className="w-5 h-5 text-emerald-500" />角色管理
          </h2>
          <p className="text-xs text-muted-foreground mt-1 max-w-xl">
            为每个角色编辑「行动原则 / 叙事摘要」、目标、信念、特质与行动空间；保存后将写入后端并参与后续仿真推理。
          </p>
        </div>
        <Button variant="outline" size="sm" className="shrink-0" onClick={() => onSetActiveTab("graph")}>
          去图谱初始化
        </Button>
      </div>

      <Card className="mb-4 border-emerald-500/25 bg-emerald-500/[0.04]">
        <CardContent className="p-4 space-y-3">
          <div className="text-sm font-semibold flex items-center gap-2">
            <Play className="w-4 h-4 text-emerald-500" />
            下一步：运行模拟
          </div>
          <p className="text-[11px] text-muted-foreground leading-relaxed">
            配置论述与轮数后点击开始，将跳转到「演化」页实时查看图谱与 Agent 逐轮行为；历史 run 与回放仍在「历史」页。
          </p>
          <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.85fr)_minmax(0,0.85fr)] gap-3">
            <div className="space-y-1 min-w-0">
              <Label className="text-[10px] text-muted-foreground">论述（写入 run 名称）</Label>
              <Input className="h-9 text-xs" value={simNarrative} onChange={(e) => onSetSimNarrative(e.target.value)} placeholder="例如：围绕某个目标的推演论述..." />
            </div>
            <div className="space-y-1 min-w-0">
              <Label className="text-[10px] text-muted-foreground">轮数（最少 1）</Label>
              <Input className="h-9 text-xs" value={simRoundsInput} onChange={(e) => onSetSimRoundsInput(e.target.value.replace(/\D/g, "").slice(0, 4))}
                onBlur={() => { const n = Math.max(1, parseInt(simRoundsInput || "2", 10) || 2); onSetSimRoundsInput(String(n)); }}
                inputMode="numeric" placeholder="2"
              />
            </div>
            <div className="space-y-1 min-w-0">
              <Label className="text-[10px] text-muted-foreground">仿真模式</Label>
              <Select value={simMode} onValueChange={(v) => onSetSimMode(v as LLMMode)}>
                <SelectTrigger className="h-9 text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {MODE_OPTIONS.map((opt) => (
                    <SelectItem key={opt.value} value={opt.value}>{opt.label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <div className="text-[10px] text-muted-foreground leading-snug">
                {MODE_OPTIONS.find((opt) => opt.value === simMode)?.hint}
              </div>
            </div>
          </div>
          <div className="rounded-lg border border-border/80 bg-background/70 px-3 py-2 text-[11px] text-muted-foreground">
            当前配置：<span className="text-foreground">{MODE_OPTIONS.find((opt) => opt.value === simMode)?.label}</span> 模式，优先真实 LLM 决策；
            报告生成默认使用 <span className="text-foreground">{MODE_OPTIONS.find((opt) => opt.value === reportMode)?.label}</span> 模式。
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" onClick={() => void onSimulate()} disabled={steps.simulate.status === "loading"}>
              {steps.simulate.status === "loading" ? <><Loader2 className="w-3.5 h-3.5 mr-2 animate-spin" />运行中…</> : "开始模拟"}
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => onSetActiveTab("evolution")}>
              打开演化页
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => { void onRefreshSimulations().then(() => onSetActiveTab("history")).catch(() => onSetActiveTab("history")); }}>
              历史与回放
            </Button>
          </div>
          {steps.simulate.status === "error" && (
            <div className="text-xs text-destructive">{steps.simulate.message}</div>
          )}
        </CardContent>
      </Card>

      {agents.length === 0 ? (
        <Card>
          <CardContent className="p-8 text-sm text-muted-foreground text-center space-y-3">
            <div>尚无角色。请先在「概览」完成抽取，再到「图谱」页点击「初始化角色」。</div>
            <div className="flex justify-center gap-2">
              <Button type="button" variant="secondary" size="sm" onClick={() => onSetActiveTab("overview")}>前往概览</Button>
              <Button type="button" size="sm" onClick={() => onSetActiveTab("graph")}>前往图谱</Button>
            </div>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-4 min-h-[560px]">
          <Card className="border-border/80 h-full min-h-0 flex flex-col">
            <CardContent className="p-3 flex flex-col min-h-0 flex-1">
              <div className="text-xs font-semibold px-1 mb-2 shrink-0">角色列表</div>
              <ScrollArea className="flex-1 pr-2">
                <div className="space-y-1">
                  {agents.map((a) => {
                    const label = entityNameById[String(a.entity_id)] || `实体 ${String(a.entity_id).slice(0, 8)}…`;
                    const sel = String(selectedAgentId) === String(a.id);
                    return (
                      <button key={a.id} type="button" onClick={() => onSetSelectedAgentId(String(a.id))}
                        className={cn("w-full text-left rounded-md border px-2.5 py-2 text-xs transition-colors", sel ? "border-emerald-500/50 bg-emerald-500/10" : "border-border hover:bg-muted/50")}
                      >
                        <div className="font-medium truncate">{label}</div>
                        <div className="text-[10px] text-muted-foreground truncate">{a.role_type} · {a.init_source}</div>
                      </button>
                    );
                  })}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>

          <Card className="border-border/80 min-h-0">
            <CardContent className="p-5 space-y-4">
              {selectedAgent ? (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="text-sm font-semibold">{entityNameById[String(selectedAgent.entity_id)] || "未命名实体"}</div>
                    <div className="flex gap-2">
                      <Button type="button" size="sm" disabled={agentSaving} onClick={() => void onSaveAgentConfig()}>
                        {agentSaving ? <><Loader2 className="w-3.5 h-3.5 mr-2 animate-spin" />保存中…</> : "保存到后端"}
                      </Button>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">角色类型 role_type</Label>
                      <Input className="h-9 text-xs" value={agentForm.role_type} onChange={(e) => onSetAgentForm((p) => ({ ...p, role_type: e.target.value }))} />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">状态</Label>
                      <Select value={agentForm.status} onValueChange={(v) => onSetAgentForm((p) => ({ ...p, status: v }))}>
                        <SelectTrigger className="h-9 text-xs"><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="active">active</SelectItem>
                          <SelectItem value="inactive">inactive</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <Label className="text-[10px] text-muted-foreground">行动原则 role_directive（注入提示词）</Label>
                    <Textarea className="min-h-[72px] text-xs" value={agentForm.role_directive} onChange={(e) => onSetAgentForm((p) => ({ ...p, role_directive: e.target.value }))} />
                  </div>
                  <div className="space-y-1">
                    <Label className="text-[10px] text-muted-foreground">叙事摘要 narrative_summary</Label>
                    <Textarea className="min-h-[56px] text-xs" value={agentForm.narrative_summary} onChange={(e) => onSetAgentForm((p) => ({ ...p, narrative_summary: e.target.value }))} />
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">目标 goals_json（每行一条）</Label>
                      <Textarea className="min-h-[120px] text-xs font-mono" value={agentForm.goals} onChange={(e) => onSetAgentForm((p) => ({ ...p, goals: e.target.value }))} />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">信念 beliefs_json（每行一条）</Label>
                      <Textarea className="min-h-[120px] text-xs font-mono" value={agentForm.beliefs} onChange={(e) => onSetAgentForm((p) => ({ ...p, beliefs: e.target.value }))} />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">特质 traits_json（每行一条）</Label>
                      <Textarea className="min-h-[100px] text-xs font-mono" value={agentForm.traits} onChange={(e) => onSetAgentForm((p) => ({ ...p, traits: e.target.value }))} />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">行动空间 action_space_json（每行一条）</Label>
                      <Textarea className="min-h-[100px] text-xs font-mono" value={agentForm.actions} onChange={(e) => onSetAgentForm((p) => ({ ...p, actions: e.target.value }))} />
                    </div>
                  </div>

                  <div className="rounded-lg border border-border/80 p-3 space-y-2 bg-muted/20">
                    <div className="text-xs font-semibold">私密叙事（案件推理）</div>
                    <label className="flex items-center gap-2 text-xs cursor-pointer select-none">
                      <input type="checkbox" className="rounded border-border" checked={agentForm.is_perpetrator}
                        onChange={(e) => onSetAgentForm((p) => ({ ...p, is_perpetrator: e.target.checked }))}
                      />
                      标记为主要涉案者（主嫌，影响 private_truth）
                    </label>
                    <div className="space-y-1">
                      <Label className="text-[10px] text-muted-foreground">hidden_facts（每行一条）</Label>
                      <Textarea className="min-h-[88px] text-xs font-mono" value={agentForm.hidden_facts} onChange={(e) => onSetAgentForm((p) => ({ ...p, hidden_facts: e.target.value }))} />
                    </div>
                  </div>
                </>
              ) : (
                <div className="text-sm text-muted-foreground">请选择左侧角色。</div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </>
  );
}
