import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  EmptyState,
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  Input,
  Label,
  Spinner,
  IconSymbol,
  useToast,
} from "@/components/ui";
import { simulations as simsApi, ApiError, type SimulationRunItem } from "@/api";
import type { UseProjectWorkspaceReturn } from "../useProjectWorkspace";

/**
 * History Tab — Phase 4b：仿真 run 列表 + 重命名 + 删除。
 * 回放（按 round 切换图谱与时间线）由 Phase 4c 在 Evolution Tab 实现。
 */
export function HistoryTab({ ws }: { ws: UseProjectWorkspaceReturn }) {
  const { projectId, runs, isLoadingRuns, refreshRuns, refresh } = ws;
  const { toast } = useToast();
  const [renameTarget, setRenameTarget] = useState<SimulationRunItem | null>(null);

  const deleteMutation = useMutation({
    mutationFn: (runId: string) => simsApi.deleteSimulation(projectId, runId),
    onSuccess: () => {
      toast({ title: "已删除", variant: "success" });
      refresh(); // 删除可能影响图谱/报告，全量刷新更稳
    },
    onError: (err) =>
      toast({
        title: "删除失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  if (isLoadingRuns) {
    return (
      <Card>
        <CardContent>
          <Spinner label="加载历史…" />
        </CardContent>
      </Card>
    );
  }

  if (!runs.length) {
    return (
      <Card>
        <CardContent>
          <EmptyState
            icon="history"
            title="尚无历史推演"
            description="到 Evolution Tab 启动一次仿真后，会在这里看到历次运行记录。"
          />
        </CardContent>
      </Card>
    );
  }

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle>
            <IconSymbol name="history" size={20} className="text-primary" />
            历史推演 · {runs.length}
          </CardTitle>
          <Button variant="ghost" size="sm" onClick={() => refreshRuns()}>
            <IconSymbol name="refresh" size={14} />
            刷新
          </Button>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-left font-body-sm text-body-sm">
              <thead className="font-label-caps text-label-caps text-outline">
                <tr>
                  <th className="py-2 pr-3">名称</th>
                  <th className="py-2 pr-3">状态</th>
                  <th className="py-2 pr-3">轮次</th>
                  <th className="py-2 pr-3">血缘</th>
                  <th className="py-2 pr-3">停止原因</th>
                  <th className="py-2 pr-3">创建</th>
                  <th className="py-2 pr-3 text-right">操作</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr
                    key={r.id}
                    className="border-t border-outline-variant/30 hover:bg-surface-container-high/40"
                  >
                    <td className="py-2 pr-3 text-on-surface">
                      <div className="flex items-center gap-1.5">
                        <IconSymbol name="play_circle" size={14} className="text-primary" />
                        <span className="truncate max-w-[260px]">{r.run_name}</span>
                      </div>
                      <div className="font-data-mono text-[11px] text-outline truncate">
                        {r.id}
                      </div>
                    </td>
                    <td className="py-2 pr-3">
                      <Badge
                        variant={
                          r.status === "completed" || r.status === "success"
                            ? "success"
                            : r.status === "failed"
                              ? "error"
                              : r.status === "running"
                                ? "primary"
                                : "outline"
                        }
                      >
                        {r.status}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 font-data-mono text-[11px] text-outline">
                      {r.current_round} / {r.max_rounds}
                    </td>
                    <td className="py-2 pr-3">
                      {r.parent_run_id ? (
                        <Badge variant="tertiary">分支</Badge>
                      ) : (
                        <span className="text-outline">主线</span>
                      )}
                    </td>
                    <td className="py-2 pr-3 font-body-sm text-[11px] text-on-surface-variant">
                      {r.stop_reason || "—"}
                    </td>
                    <td className="py-2 pr-3 font-data-mono text-[11px] text-outline">
                      {new Date(r.created_at).toLocaleString("zh-CN")}
                    </td>
                    <td className="py-2 pr-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => setRenameTarget(r)}
                          title="重命名"
                        >
                          <IconSymbol name="edit" size={14} />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-error hover:bg-error-container/30"
                          onClick={() => {
                            if (window.confirm(`删除推演「${r.run_name}」？`)) {
                              deleteMutation.mutate(r.id);
                            }
                          }}
                          disabled={deleteMutation.isPending}
                          title="删除"
                        >
                          <IconSymbol name="delete" size={14} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <RunRenameDialog
        run={renameTarget}
        projectId={projectId}
        onClose={() => setRenameTarget(null)}
        onSaved={() => {
          setRenameTarget(null);
          refreshRuns();
        }}
      />
    </>
  );
}

/* ============ RunRenameDialog ============ */

function RunRenameDialog({
  run,
  projectId,
  onClose,
  onSaved,
}: {
  run: SimulationRunItem | null;
  projectId: string;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { toast } = useToast();
  const [name, setName] = useState(run?.run_name ?? "");
  const open = !!run;

  // 当 run 变化时同步 name
  if (run && name === "" && run.run_name !== "") {
    setName(run.run_name);
  }

  const renameMutation = useMutation({
    mutationFn: () => {
      if (!run) throw new Error("no run");
      return simsApi.updateSimulation(projectId, run.id, { run_name: name.trim() });
    },
    onSuccess: () => {
      toast({ title: "已重命名", variant: "success" });
      setName("");
      onSaved();
    },
    onError: (err) =>
      toast({
        title: "重命名失败",
        description: err instanceof ApiError ? err.message : String(err),
        variant: "error",
      }),
  });

  const handleClose = () => {
    setName("");
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={(o) => !o && handleClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            <IconSymbol name="edit" size={18} className="mr-1.5 align-middle" />
            重命名推演
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-1">
          <Label>新名称</Label>
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={120}
            autoFocus
          />
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={handleClose}>
            取消
          </Button>
          <Button
            onClick={() => renameMutation.mutate()}
            disabled={!name.trim() || renameMutation.isPending}
          >
            {renameMutation.isPending ? <Spinner /> : "保存"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
