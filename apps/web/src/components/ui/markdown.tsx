import { useMemo } from "react";
import { cn } from "@/lib/utils";

/**
 * 轻量 Markdown 渲染器（无第三方依赖）。
 * 支持：标题（#-######）、有序/无序列表、行内代码、加粗、斜体、链接、代码块、分隔线。
 *
 * Phase 4 ReportView 需要更复杂的渲染时，可以无痛切到 react-markdown。
 */

export interface MarkdownProps {
  children?: string | null | undefined;
  className?: string;
}

function escapeHtml(str: string): string {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function renderInline(text: string): string {
  let out = escapeHtml(text);
  // 行内代码：`code`
  out = out.replace(/`([^`]+)`/g, '<code class="px-1 py-0.5 rounded bg-surface-container-high font-data-mono text-[12px] text-tertiary">$1</code>');
  // 加粗：**bold**
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong class="font-semibold text-on-surface">$1</strong>');
  // 斜体：*italic*
  out = out.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, '$1<em class="italic">$2</em>');
  // 链接：[text](url)
  out = out.replace(
    /\[([^\]]+)\]\(([^)]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener noreferrer" class="text-primary underline hover:text-primary-fixed">$1</a>',
  );
  return out;
}

function markdownToHtml(md: string): string {
  const lines = md.split(/\r?\n/);
  const out: string[] = [];
  let inCodeBlock = false;
  let codeBuffer: string[] = [];
  let codeLang = "";
  let listType: "ul" | "ol" | null = null;

  const closeList = () => {
    if (listType) {
      out.push(`</${listType}>`);
      listType = null;
    }
  };

  for (const raw of lines) {
    const line = raw.trimEnd();

    // 代码块围栏
    const fenceMatch = /^```(\w*)\s*$/.exec(line);
    if (fenceMatch) {
      if (inCodeBlock) {
        out.push(
          `<pre data-lang="${codeLang}" class="my-2 font-data-mono text-data-mono text-[12px] bg-surface-container-lowest border border-outline-variant/30 rounded p-3 overflow-x-auto whitespace-pre">${escapeHtml(codeBuffer.join("\n"))}</pre>`,
        );
        codeBuffer = [];
        inCodeBlock = false;
      } else {
        closeList();
        codeLang = fenceMatch[1] ?? "";
        inCodeBlock = true;
      }
      continue;
    }
    if (inCodeBlock) {
      codeBuffer.push(raw);
      continue;
    }

    // 空行
    if (!line) {
      closeList();
      continue;
    }

    // 标题
    const heading = /^(#{1,6})\s+(.*)$/.exec(line);
    if (heading) {
      closeList();
      const level = heading[1].length;
      const cls =
        level === 1
          ? "font-h1 text-h1 text-on-surface mt-4 mb-2"
          : level === 2
            ? "font-h2 text-h2 text-on-surface mt-3 mb-1.5"
            : "font-h2 text-body-lg text-on-surface mt-2 mb-1";
      out.push(`<h${level} class="${cls}">${renderInline(heading[2])}</h${level}>`);
      continue;
    }

    // 分隔线
    if (/^---+$/.test(line)) {
      closeList();
      out.push('<hr class="my-3 border-outline-variant/40" />');
      continue;
    }

    // 有序/无序列表
    const ol = /^(\d+)\.\s+(.*)$/.exec(line);
    const ul = /^[-*]\s+(.*)$/.exec(line);
    if (ol) {
      if (listType !== "ol") {
        closeList();
        listType = "ol";
        out.push('<ol class="list-decimal pl-5 my-1 space-y-0.5">');
      }
      out.push(`<li class="font-body-sm text-body-sm">${renderInline(ol[2])}</li>`);
      continue;
    }
    if (ul) {
      if (listType !== "ul") {
        closeList();
        listType = "ul";
        out.push('<ul class="list-disc pl-5 my-1 space-y-0.5">');
      }
      out.push(`<li class="font-body-sm text-body-sm">${renderInline(ul[1])}</li>`);
      continue;
    }

    closeList();
    out.push(`<p class="font-body-sm text-body-sm leading-relaxed my-1.5">${renderInline(line)}</p>`);
  }
  closeList();
  if (inCodeBlock) {
    out.push(
      `<pre data-lang="${codeLang}" class="my-2 font-data-mono text-data-mono text-[12px] bg-surface-container-lowest border border-outline-variant/30 rounded p-3 overflow-x-auto whitespace-pre">${escapeHtml(codeBuffer.join("\n"))}</pre>`,
    );
  }
  return out.join("\n");
}

export function Markdown({ children, className }: MarkdownProps) {
  const html = useMemo(() => (children ? markdownToHtml(children) : ""), [children]);
  if (!children) return null;
  return (
    <div
      className={cn("text-on-surface-variant", className)}
      // 内容来源：受控的报告/AI 输出文本，已做 HTML escape
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
