import { type ClassValue, clsx } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatDate(iso: string) {
  return new Date(iso).toLocaleString("zh-CN", {
    month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
  })
}

export function pct(v: number | null | undefined) {
  if (v == null) return "—"
  return `${(v * 100).toFixed(0)}%`
}

export function truncateText(value: string | null | undefined, max = 20) {
  const text = (value ?? "").trim()
  if (!text) return "—"
  if (text.length <= max) return text
  return `${text.slice(0, Math.max(1, max - 1))}…`
}

export function truncateMiddle(value: string | null | undefined, head = 8, tail = 6) {
  const text = (value ?? "").trim()
  if (!text) return "—"
  if (text.length <= head + tail + 1) return text
  return `${text.slice(0, head)}…${text.slice(-tail)}`
}
