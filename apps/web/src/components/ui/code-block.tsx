import { forwardRef, type HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

/**
 * CodeBlock：终端样式的等宽代码块（用于 SSE 日志、JSON 输出、原始 prompt 等）。
 */
export interface CodeBlockProps extends HTMLAttributes<HTMLPreElement> {
  /** 语言标记（仅作 data 属性，未来可接 highlighter） */
  language?: string;
}

export const CodeBlock = forwardRef<HTMLPreElement, CodeBlockProps>(function CodeBlock(
  { className, language, children, ...props },
  ref,
) {
  return (
    <pre
      ref={ref}
      data-language={language}
      className={cn(
        "font-data-mono text-data-mono text-[12px] leading-relaxed",
        "bg-surface-container-lowest border border-outline-variant/30 rounded p-3",
        "overflow-x-auto whitespace-pre text-on-surface",
        className,
      )}
      {...props}
    >
      {children}
    </pre>
  );
});
