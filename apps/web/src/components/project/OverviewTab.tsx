import { FileText, Network, Upload, Loader2, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { StatCard } from "./utils";
import type { DocumentItem, ProjectDetail } from "@/lib/api";
import type { StepKey, StepState } from "./constants";

interface OverviewTabProps {
  project: ProjectDetail | undefined;
  documents: DocumentItem[];
  entities: unknown[];
  agents: unknown[];
  timeline: unknown[];
  steps: Record<StepKey, StepState>;
  extractMaxEntities: string;
  extractMaxRelationships: string;
  onSetExtractMaxEntities: (v: string) => void;
  onSetExtractMaxRelationships: (v: string) => void;
  onImportDemo: () => Promise<void>;
  onExtract: () => Promise<void>;
  onUpload: (e: React.ChangeEvent<HTMLInputElement>) => Promise<void>;
  onDeleteDocument: (did: string) => Promise<void>;
}

export function OverviewTab({
  project, documents, entities, agents, timeline,
  steps, extractMaxEntities, extractMaxRelationships,
  onSetExtractMaxEntities, onSetExtractMaxRelationships,
  onImportDemo, onExtract, onUpload, onDeleteDocument,
}: OverviewTabProps) {
  return (
    <>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        <StatCard label="文档" value={documents.length} />
        <StatCard label="实体" value={entities.length} />
        <StatCard label="角色" value={agents.length} />
        <StatCard label="事件" value={timeline.length} />
      </div>
      {project?.description && (
        <Card className="mb-6"><CardContent className="p-4 text-sm text-muted-foreground">{project.description}</CardContent></Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
        <Card className="border-border/80">
          <CardContent className="p-5 space-y-3">
            <div className="text-sm font-semibold">导入材料</div>
            <p className="text-xs text-muted-foreground leading-snug">
              支持示例导入或本地上传。材料列表可在下方管理（删除/增补）。
            </p>
            <div className="flex flex-col sm:flex-row gap-2">
              <Button
                type="button" size="sm" variant="secondary"
                className="justify-start h-9 text-xs"
                disabled={steps.import.status === "loading" || project?.scenario_type !== "case_reasoning"}
                onClick={() => void onImportDemo()}
              >
                <FileText className="w-3.5 h-3.5 mr-2 shrink-0" />
                导入示例材料
              </Button>
              <label className="flex flex-1 flex-col items-center justify-center gap-1 rounded-md border border-dashed border-border py-2.5 px-2 text-xs text-muted-foreground hover:bg-muted/40 cursor-pointer transition-colors">
                <span className="flex items-center gap-1.5">
                  <Upload className="w-3.5 h-3.5" />
                  上传本地文件
                </span>
                <input type="file" className="hidden" onChange={onUpload} accept=".pdf,.docx,.txt,.md,.json,.csv" />
              </label>
            </div>
          </CardContent>
        </Card>

        <Card className="border-border/80">
          <CardContent className="p-5 space-y-3">
            <div className="text-sm font-semibold">抽取图谱（LLM）</div>
            <p className="text-xs text-muted-foreground leading-snug">
              点击开始后切换到「图谱」页签并流式显示构建过程；完成后可切换到时间线查看事件。
            </p>
            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1 min-w-0">
                <Label className="text-[10px] text-muted-foreground">实体上限</Label>
                <Input className="h-8 text-xs" inputMode="numeric" value={extractMaxEntities} onChange={(e) => onSetExtractMaxEntities(e.target.value)} />
              </div>
              <div className="space-y-1 min-w-0">
                <Label className="text-[10px] text-muted-foreground">关系上限</Label>
                <Input className="h-8 text-xs" inputMode="numeric" value={extractMaxRelationships} onChange={(e) => onSetExtractMaxRelationships(e.target.value)} />
              </div>
            </div>
            <Button
              type="button" size="sm" className="w-full h-9 text-xs bg-emerald-600 hover:bg-emerald-700 text-white"
              disabled={steps.import.status !== "done" || steps.extract.status === "loading"}
              onClick={() => void onExtract()}
            >
              {steps.extract.status === "loading" ? (
                <><Loader2 className="w-3.5 h-3.5 mr-2 animate-spin" /> 抽取中…</>
              ) : (
                <><Network className="w-3.5 h-3.5 mr-2" /> 开始 LLM 抽取</>
              )}
            </Button>
          </CardContent>
        </Card>
      </div>

      {documents.length > 0 && (
        <Card className="border-border/80">
          <CardContent className="p-5 space-y-2">
            <div className="text-sm font-semibold flex items-center justify-between gap-2">
              <span>已导入材料</span>
              <Badge variant="secondary" className="text-[10px]">{documents.length}</Badge>
            </div>
            <ScrollArea className="h-[220px] pr-2">
              <div className="space-y-1">
                {documents.map((d) => (
                  <div key={d.id} className="flex items-center gap-2 px-2 py-2 rounded-md text-xs text-muted-foreground hover:bg-muted/50 group border border-transparent hover:border-border">
                    <FileText className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate flex-1">{d.name}</span>
                    <Badge variant="outline" className="text-[9px] shrink-0">{d.parse_status}</Badge>
                    <button
                      type="button" className="shrink-0 p-1 rounded opacity-60 group-hover:opacity-100 text-muted-foreground hover:text-destructive"
                      onClick={() => void onDeleteDocument(d.id)} title="删除材料"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>
      )}
    </>
  );
}
