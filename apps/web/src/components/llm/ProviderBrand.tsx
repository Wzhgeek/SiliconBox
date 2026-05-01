import { useState } from "react";
import { cn } from "@/lib/utils";

// 本地资源：src/assets/llm-logos/（当前仓库为 SVG）
import openaiSvg from "@/assets/llm-logos/openai.svg";
import anthropicSvg from "@/assets/llm-logos/anthropic.svg";
import deepseekSvg from "@/assets/llm-logos/deepseek-color.svg";
import googleSvg from "@/assets/llm-logos/google-color.svg";
import geminiSvg from "@/assets/llm-logos/gemini-color.svg";
import cohereSvg from "@/assets/llm-logos/cohere-color.svg";
import mistralSvg from "@/assets/llm-logos/mistral-color.svg";
import metaSvg from "@/assets/llm-logos/meta-color.svg";
import microsoftSvg from "@/assets/llm-logos/microsoft-color.svg";
import alibabacloudSvg from "@/assets/llm-logos/alibabacloud-color.svg";
import bailianSvg from "@/assets/llm-logos/bailian-color.svg";
import bytedanceSvg from "@/assets/llm-logos/bytedance-color.svg";
import doubaoSvg from "@/assets/llm-logos/doubao-color.svg";
import ollamaSvg from "@/assets/llm-logos/ollama.svg";
import zhipuSvg from "@/assets/llm-logos/zhipu-color.svg";
import openrouterSvg from "@/assets/llm-logos/openrouter.svg";
import huggingfaceSvg from "@/assets/llm-logos/huggingface-color.svg";
import grokSvg from "@/assets/llm-logos/grok.svg";
import claudeColorSvg from "@/assets/llm-logos/claude-color.svg";

const LOCAL_LOGOS: Record<string, string> = {
  openai: openaiSvg,
  anthropic: anthropicSvg,
  claude: claudeColorSvg,
  deepseek: deepseekSvg,
  google: googleSvg,
  gemini: geminiSvg,
  cohere: cohereSvg,
  mistral: mistralSvg,
  /** xAI 系 */
  xai: grokSvg,
  metaai: metaSvg,
  llama: metaSvg,
  azure: microsoftSvg,
  microsoft: microsoftSvg,
  dashscope: alibabacloudSvg,
  aliyun: alibabacloudSvg,
  alibaba: alibabacloudSvg,
  bailian: bailianSvg,
  bytedance: bytedanceSvg,
  volcengine: bytedanceSvg,
  /** 豆包/火山 视觉可单独用 doubao 色标 */
  doubao: doubaoSvg,
  bytes: bytedanceSvg,
  ollama: ollamaSvg,
  ollama_local: ollamaSvg,
  /** 常见聚合 */
  zhipu: zhipuSvg,
  openrouter: openrouterSvg,
  hf: huggingfaceSvg,
  huggingface: huggingfaceSvg,
  /** Kimi / Moonshot 与智谱同生态常见替代展示（无独立资源时） */
  kimi: zhipuSvg,
  moonshot: zhipuSvg,
  /** Silicon 系：无专图，用 openrouter 作为聚合网关代称 */
  silicon: openrouterSvg,
  siliconflow: openrouterSvg,
};

function normalizeCode(code: string): string {
  return code.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_");
}

function normalizedAliases(providerCode: string, displayName?: string): string[] {
  const aliases = new Set<string>();
  const c = normalizeCode(providerCode || "");
  const d = normalizeCode(displayName || "");
  if (c) aliases.add(c);
  if (d) aliases.add(d);
  if (d.includes("字节") || c.includes("bytedance")) aliases.add("bytedance");
  if (d.includes("豆包") || c.includes("doubao")) aliases.add("doubao");
  if (d.includes("火山") || c.includes("volc") || c.includes("volcengine")) aliases.add("volcengine");
  if (d.includes("阿里") || c.includes("bailian")) {
    aliases.add("aliyun");
    if (c.includes("bailian") || d.includes("百炼")) aliases.add("bailian");
  }
  if (d.includes("通义") || c.includes("qwen") || c.includes("dashscope")) {
    aliases.add("dashscope");
  }
  if (c.includes("kimi") || c.includes("moonshot")) {
    aliases.add("kimi");
    aliases.add("moonshot");
  }
  if (c.includes("ollama")) {
    aliases.add("ollama");
  }
  return Array.from(aliases);
}

function monogram(code: string): string {
  const p = code.replace(/_/g, " ").trim();
  if (!p) return "?";
  const parts = p.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return p.slice(0, 2).toUpperCase();
}

function hueFromString(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) % 360;
  return h;
}

/** 返回可放在 <img src=...> 的 URL（Vite 将 SVG/PNG 解析为资源 URL） */
export function providerIconUrl(providerCode: string, displayName?: string): string | null {
  const aliases = normalizedAliases(providerCode, displayName);
  for (const alias of aliases) {
    if (LOCAL_LOGOS[alias]) return LOCAL_LOGOS[alias];
  }
  for (const alias of aliases) {
    for (const [k, v] of Object.entries(LOCAL_LOGOS)) {
      if (!v) continue;
      if (alias.includes(k) || k.includes(alias)) {
        return v;
      }
    }
  }
  return null;
}

function isOllamaProvider(providerCode: string, displayName?: string): boolean {
  if (/ollama/i.test(providerCode)) return true;
  if (displayName && /ollama/i.test(displayName)) return true;
  return false;
}

export function ProviderBrandAvatar({
  providerCode,
  displayName,
  className,
  size = 40,
}: {
  providerCode: string;
  displayName?: string;
  className?: string;
  /** 像素边长 */
  size?: number;
}) {
  const [imgOk, setImgOk] = useState(true);
  const url = providerIconUrl(providerCode, displayName);
  const ollamaLike = isOllamaProvider(providerCode, displayName);
  const hue = hueFromString(providerCode || displayName || "x");
  const label = monogram(displayName || providerCode || "?");

  if (url && imgOk) {
    // ollama.svg 使用 currentColor，作为 <img> 时多为黑色，深色背景下几乎看不见，需浅色底衬
    if (ollamaLike) {
      return (
        <div
          className={cn(
            "rounded-lg border border-zinc-300/80 dark:border-zinc-600/90 shrink-0",
            "bg-zinc-100 dark:bg-zinc-200",
            "flex items-center justify-center p-1.5 min-h-0 min-w-0 ring-1 ring-black/5 dark:ring-white/10",
            className,
          )}
          style={{ width: size, height: size }}
        >
          <img
            src={url}
            alt=""
            loading="lazy"
            referrerPolicy="no-referrer"
            className="h-full w-full min-h-0 min-w-0 object-contain"
            onError={() => setImgOk(false)}
          />
        </div>
      );
    }
    return (
      <img
        src={url}
        alt=""
        width={size}
        height={size}
        loading="lazy"
        referrerPolicy="no-referrer"
        className={cn("rounded-lg border border-border/80 bg-background object-contain p-1 shrink-0", className)}
        onError={() => setImgOk(false)}
      />
    );
  }

  return (
    <div
      className={cn(
        "rounded-lg border border-border/80 shrink-0 flex items-center justify-center text-[11px] font-bold text-white shadow-inner",
        className,
      )}
      style={{
        width: size,
        height: size,
        background: `linear-gradient(135deg, hsl(${hue} 55% 42%), hsl(${(hue + 40) % 360} 60% 32%))`,
      }}
    >
      {label}
    </div>
  );
}
