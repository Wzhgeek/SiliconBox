import { forwardRef, useImperativeHandle, useMemo, useState, useEffect } from "react";
import { cn } from "@/lib/utils";
import { Textarea } from "./textarea";

/**
 * JSON 编辑器（受控 + 解析校验）。
 *
 * 业务背景（参见 notes 11.11.2）：
 *   场景配置中存在大量 JSON 字段（entity_match_rules / config_json 等），
 *   提交前必须 parse 成对象，失败时阻止请求并提示错误。
 *
 * 用法：
 *   const ref = useRef<JsonEditorHandle>(null);
 *   <JsonEditor ref={ref} value={text} onChange={setText} />
 *   const obj = ref.current?.parse(); // 失败抛 SyntaxError
 *
 * 也可通过 onValidChange 回调订阅"是否合法"的状态。
 */

export interface JsonEditorHandle {
  /** 解析当前文本，失败抛 SyntaxError */
  parse: () => unknown;
  /** 当前是否合法 */
  isValid: () => boolean;
  /** 当前错误信息 */
  error: () => string | null;
}

export interface JsonEditorProps {
  value: string;
  onChange: (text: string) => void;
  onValidChange?: (valid: boolean, error: string | null) => void;
  rows?: number;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
  /** 是否在 onChange 时格式化（默认否，用户主动按按钮） */
  /** 提交时若为空字符串，是否当作 null/undefined（场景子资源常见） */
  allowEmpty?: boolean;
}

export const JsonEditor = forwardRef<JsonEditorHandle, JsonEditorProps>(function JsonEditor(
  { value, onChange, onValidChange, rows = 8, placeholder, disabled, className, allowEmpty = true },
  ref,
) {
  const [error, setError] = useState<string | null>(null);

  const validate = useMemo(() => {
    return (text: string): { ok: true; data: unknown } | { ok: false; err: string } => {
      const trimmed = text.trim();
      if (!trimmed) {
        return allowEmpty ? { ok: true, data: undefined } : { ok: false, err: "JSON 不能为空" };
      }
      try {
        return { ok: true, data: JSON.parse(trimmed) };
      } catch (e) {
        return { ok: false, err: (e as Error).message };
      }
    };
  }, [allowEmpty]);

  // 输入变化时实时校验
  useEffect(() => {
    const result = validate(value);
    const next = result.ok ? null : result.err;
    setError(next);
    onValidChange?.(result.ok, next);
  }, [value, validate, onValidChange]);

  useImperativeHandle(
    ref,
    () => ({
      parse: () => {
        const result = validate(value);
        if (!result.ok) throw new SyntaxError(result.err);
        return result.data;
      },
      isValid: () => validate(value).ok,
      error: () => error,
    }),
    [value, validate, error],
  );

  const handleFormat = () => {
    const result = validate(value);
    if (result.ok && result.data !== undefined) {
      onChange(JSON.stringify(result.data, null, 2));
    }
  };

  return (
    <div className={cn("flex flex-col gap-1", className)}>
      <Textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        rows={rows}
        placeholder={placeholder ?? '{ "key": "value" }'}
        disabled={disabled}
        spellCheck={false}
        className={cn(
          "font-data-mono text-data-mono",
          error && "border-error/60 focus:border-error/60 focus:ring-error/20",
        )}
      />
      <div className="flex items-center justify-between gap-2 min-h-[18px]">
        <span className={cn("font-body-sm text-[11px]", error ? "text-error" : "text-secondary-fixed")}>
          {error ? `× ${error}` : value.trim() ? "✓ JSON 合法" : ""}
        </span>
        <button
          type="button"
          onClick={handleFormat}
          disabled={disabled || !!error || !value.trim()}
          className="font-label-caps text-[10px] text-primary hover:text-primary-fixed disabled:opacity-40 disabled:pointer-events-none"
        >
          格式化
        </button>
      </div>
    </div>
  );
});
