import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { AlertTriangle, Info } from "lucide-react";

/**
 * 产品化的确认对话框：替代 `window.confirm(...)`。
 *
 * 用法：
 * ```ts
 * import { confirm } from "@/lib/confirm";
 * if (!(await confirm({ title: "确认删除此项目？", danger: true }))) return;
 * await api.deleteProject(id);
 * ```
 *
 * 必须在应用根部挂载 `<ConfirmHost />` 一次（通常放在 AppLayout 里）。
 * 未挂载时自动降级为 `window.confirm()` 保证功能可用。
 */

export interface ConfirmOptions {
  /** 标题（简短，必填） */
  title: string;
  /** 描述文本（一段话说明影响范围） */
  description?: string;
  /** 确认按钮文字，默认「确认」 */
  confirmText?: string;
  /** 取消按钮文字，默认「取消」 */
  cancelText?: string;
  /** 是否为危险操作（按钮变红 + 图标变警示） */
  danger?: boolean;
  /** 需要用户输入指定字符串才能确认（如 "DELETE"），防误点 */
  requireText?: string;
  /** 影响范围说明（列表形式，展示在 description 下方） */
  affectedItems?: string[];
}

type Resolver = (ok: boolean) => void;
type OpenFn = (opts: ConfirmOptions) => Promise<boolean>;

let openRef: OpenFn | null = null;

/**
 * 打开确认对话框。返回 Promise<boolean>：true=确认，false=取消。
 * 若 ConfirmHost 未挂载则降级到 window.confirm。
 */
export function confirm(opts: ConfirmOptions): Promise<boolean> {
  if (!openRef) {
    // 降级：拼接 title + description 作为文本
    const text = [opts.title, opts.description].filter(Boolean).join("\n\n");
    return Promise.resolve(window.confirm(text));
  }
  return openRef(opts);
}

interface QueueItem {
  opts: ConfirmOptions;
  resolver: Resolver;
}

/**
 * 应用根部挂载一次；监听全局 confirm() 调用并渲染 Dialog。
 */
export function ConfirmHost() {
  const [state, setState] = useState<QueueItem | null>(null);
  const [input, setInput] = useState("");
  const stateRef = useRef<QueueItem | null>(null);
  stateRef.current = state;

  useEffect(() => {
    openRef = (opts) =>
      new Promise<boolean>((resolve) => {
        setInput("");
        setState({ opts, resolver: resolve });
      });
    return () => {
      openRef = null;
      // 卸载时若有未解决的 promise，视为取消
      if (stateRef.current) stateRef.current.resolver(false);
    };
  }, []);

  const close = useCallback(
    (ok: boolean) => {
      setState((prev) => {
        if (prev) prev.resolver(ok);
        return null;
      });
      setInput("");
    },
    [],
  );

  if (!state) return null;
  const { opts } = state;
  const needText = opts.requireText;
  const canConfirm = !needText || input === needText;

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) close(false);
      }}
    >
      <DialogContent className="max-w-md" onEscapeKeyDown={() => close(false)}>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            {opts.danger ? (
              <AlertTriangle className="h-5 w-5 text-destructive shrink-0" />
            ) : (
              <Info className="h-5 w-5 text-emerald-500 shrink-0" />
            )}
            <span>{opts.title}</span>
          </DialogTitle>
          {opts.description && (
            <DialogDescription className="pt-1 whitespace-pre-wrap leading-relaxed">
              {opts.description}
            </DialogDescription>
          )}
        </DialogHeader>

        {opts.affectedItems && opts.affectedItems.length > 0 && (
          <div className="rounded-md border border-border bg-muted/40 px-3 py-2 text-xs text-muted-foreground">
            <div className="mb-1.5 font-medium text-foreground">影响范围</div>
            <ul className="space-y-0.5">
              {opts.affectedItems.map((it, i) => (
                <li key={i} className="truncate">• {it}</li>
              ))}
            </ul>
          </div>
        )}

        {needText && (
          <div className="space-y-2 text-sm">
            <p className="text-muted-foreground">
              请输入
              <code className="mx-1 px-1.5 py-0.5 rounded bg-muted font-mono text-xs text-foreground">
                {needText}
              </code>
              以确认：
            </p>
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={needText}
              autoFocus
            />
          </div>
        )}

        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="outline" onClick={() => close(false)}>
            {opts.cancelText || "取消"}
          </Button>
          <Button
            variant={opts.danger ? "destructive" : "default"}
            onClick={() => close(true)}
            disabled={!canConfirm}
          >
            {opts.confirmText || "确认"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
