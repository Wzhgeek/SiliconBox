import { useState } from "react";
import { cn } from "@/lib/utils";

/** simpleicons.org CDN — 失败时回退为字母徽标 */
const SIMPLE_ICON_SLUG: Record<string, { slug: string; color?: string }> = {
  openai: { slug: "openai", color: "412991" },
  anthropic: { slug: "anthropic", color: "191919" },
  deepseek: { slug: "deepseek", color: "4D6BFE" },
  google: { slug: "google", color: "4285F4" },
  gemini: { slug: "google", color: "4285F4" },
  moonshot: { slug: "moonshot", color: "000000" },
  kimi: { slug: "moonshot", color: "000000" },
  siliconflow: { slug: "siliconlabs", color: "009999" },
  silicon: { slug: "siliconlabs", color: "009999" },
  volcengine: { slug: "bytedance", color: "3C8CFF" },
  bytedance: { slug: "bytedance", color: "3C8CFF" },
  doubao: { slug: "bytedance", color: "3C8CFF" },
  bytes: { slug: "bytedance", color: "3C8CFF" },
  dashscope: { slug: "alibabacloud", color: "FF6A00" },
  aliyun: { slug: "alibabacloud", color: "FF6A00" },
  azure: { slug: "microsoftazure", color: "0078D4" },
  cohere: { slug: "cohere", color: "39594D" },
  mistral: { slug: "mistralai", color: "FA520F" },
  groq: { slug: "groq", color: "F55036" },
  ollama: { slug: "ollama", color: "000000" },
  local: { slug: "robotframework", color: "00C0B3" },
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
  if (d.includes("字节")) aliases.add("bytedance");
  if (d.includes("豆包")) aliases.add("doubao");
  if (d.includes("火山")) aliases.add("volcengine");
  if (d.includes("阿里")) aliases.add("aliyun");
  if (d.includes("通义")) aliases.add("dashscope");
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

export function providerIconUrl(providerCode: string, displayName?: string): string | null {
  const aliases = normalizedAliases(providerCode, displayName);
  for (const alias of aliases) {
    if (SIMPLE_ICON_SLUG[alias]) {
      const v = SIMPLE_ICON_SLUG[alias];
      const hex = v.color ?? "666666";
      return `https://cdn.simpleicons.org/${v.slug}/${hex}`;
    }
  }
  for (const alias of aliases) {
    for (const [k, v] of Object.entries(SIMPLE_ICON_SLUG)) {
      if (alias.includes(k) || k.includes(alias)) {
        const hex = v.color ?? "666666";
        return `https://cdn.simpleicons.org/${v.slug}/${hex}`;
      }
    }
  }
  return null;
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
  const hue = hueFromString(providerCode || displayName || "x");
  const label = monogram(displayName || providerCode || "?");

  if (url && imgOk) {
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
