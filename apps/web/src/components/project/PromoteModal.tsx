interface PromoteModalProps {
  promoteOpen: boolean;
  promoteNode: { id: string; type: string; label: string } | null;
  promoteRoleType: string;
  promoting: boolean;
  onSetPromoteRoleType: (v: string) => void;
  onConfirmPromote: () => Promise<void>;
  onClose: () => void;
}

export function PromoteModal({
  promoteOpen, promoteNode, promoteRoleType, promoting,
  onSetPromoteRoleType, onConfirmPromote, onClose,
}: PromoteModalProps) {
  if (!promoteOpen || !promoteNode) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
      <div className="w-full max-w-md rounded-xl border border-border bg-card shadow-lg p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold">提升为 Agent</h3>
            <div className="text-xs text-muted-foreground mt-1">
              节点：{promoteNode.label || "—"}（{promoteNode.id.slice(0, 8)}）
            </div>
          </div>
          <button className="text-muted-foreground hover:text-foreground text-sm" onClick={onClose} disabled={promoting}>
            关闭
          </button>
        </div>
        <div className="mt-4 space-y-2">
          <div className="text-xs text-muted-foreground">role_type（将来在 agent 决策与汇总中展示/区分）</div>
          <input
            className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground outline-none focus:ring-2 focus:ring-emerald-500/40"
            value={promoteRoleType} onChange={(e) => onSetPromoteRoleType(e.target.value)}
            placeholder="agent" disabled={promoting}
          />
          <div className="text-[11px] text-muted-foreground pt-1">
            例如：`agent`、`witness`、`investigator`。如果你不确定，直接使用默认即可。
          </div>
        </div>
        <div className="mt-5 flex items-center gap-2 justify-end">
          <button
            className="px-3 py-2 rounded-md text-sm text-muted-foreground hover:text-foreground hover:bg-secondary transition-colors"
            onClick={onClose} disabled={promoting}
          >
            取消
          </button>
          <button
            className="px-3 py-2 rounded-md text-sm text-white bg-emerald-600 hover:bg-emerald-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
            onClick={onConfirmPromote} disabled={promoting}
          >
            {promoting ? "提升中..." : "确认提升"}
          </button>
        </div>
      </div>
    </div>
  );
}
