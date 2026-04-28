/**
 * Silicon Sandbox API 客户端基础设施。
 *
 * 三类请求：
 *   - request<T>(method, path, opts) ：JSON API，统一解包 ApiResponse<T>
 *   - upload<T>(path, file, extra)   ：FormData 上传文件
 *   - sseStream(path, body, handlers): SSE 流式（POST + ReadableStream）
 *   - downloadBlob(path, params)     ：下载二进制（report PDF / docx 等）
 *   - getText(path, params)          ：拉取纯文本（document preview / md report）
 *
 * 鉴权：
 *   - 默认无 API Key（开发模式）
 *   - 设置 VITE_API_KEY 后，所有请求自动注入 X-API-Key
 *
 * 业务不变量（参见 frontend-migration-logic-notes.md 第 9 章）：
 *   - 普通 JSON API：HTTP 非 2xx 抛 `API ${status}: ${text}`；
 *     json.code !== 0 抛 json.message；成功只返回 json.data
 *   - 文件上传走 FormData，不要手动设置 Content-Type
 *   - SSE 解析两种事件格式：
 *       data: {...}\n\n
 *       event: round_completed\ndata: {...}\n\n
 */

const API_BASE = import.meta.env.VITE_API_BASE || "/api/v1";
const API_KEY = import.meta.env.VITE_API_KEY;

export interface ApiResponse<T> {
  code: number;
  message: string;
  data: T;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
    public readonly code?: number,
    public readonly raw?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface RequestOptions {
  /** 查询字符串参数 */
  query?: Record<string, string | number | boolean | undefined | null>;
  /** JSON body — 任何可序列化对象 */
  body?: unknown;
  /** 额外请求头 */
  headers?: Record<string, string>;
  /** AbortSignal，外部可中断 */
  signal?: AbortSignal;
}

function buildUrl(path: string, query?: RequestOptions["query"]): string {
  const url = new URL(API_BASE + path, window.location.origin);
  if (query) {
    for (const [k, v] of Object.entries(query)) {
      if (v === undefined || v === null) continue;
      url.searchParams.set(k, String(v));
    }
  }
  // 如果 API_BASE 是绝对 URL（VITE_API_BASE=https://...），保留绝对；
  // 如果是相对（默认 /api/v1），window.location.origin 会被吃掉，但 url.pathname+search 仍可用
  return API_BASE.startsWith("http")
    ? url.toString()
    : url.pathname + url.search;
}

function authHeaders(): Record<string, string> {
  return API_KEY ? { "X-API-Key": API_KEY } : {};
}

/**
 * JSON API 请求。HTTP 非 2xx 或 ApiResponse.code !== 0 都会抛 ApiError。
 */
export async function request<T>(
  method: "GET" | "POST" | "PATCH" | "DELETE" | "PUT",
  path: string,
  opts: RequestOptions = {},
): Promise<T> {
  const url = buildUrl(path, opts.query);
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...authHeaders(),
    ...opts.headers,
  };
  let body: BodyInit | undefined;
  if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  const res = await fetch(url, { method, headers, body, signal: opts.signal });
  if (!res.ok) {
    const text = await res.text();
    throw new ApiError(`API ${res.status}: ${text}`, res.status, undefined, text);
  }
  // 204 No Content
  if (res.status === 204) return undefined as T;
  const json = (await res.json()) as ApiResponse<T>;
  if (json.code !== 0) {
    throw new ApiError(json.message ?? "请求失败", res.status, json.code, json);
  }
  return json.data;
}

/**
 * 表单上传文件。后端通常要求字段名 "file"。
 */
export async function upload<T>(
  path: string,
  file: File,
  extra: Record<string, string> = {},
): Promise<T> {
  const url = buildUrl(path);
  const fd = new FormData();
  fd.append("file", file);
  for (const [k, v] of Object.entries(extra)) {
    fd.append(k, v);
  }
  const res = await fetch(url, {
    method: "POST",
    headers: { ...authHeaders() },
    body: fd,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new ApiError(`API ${res.status}: ${text}`, res.status, undefined, text);
  }
  const json = (await res.json()) as ApiResponse<T>;
  if (json.code !== 0) {
    throw new ApiError(json.message ?? "上传失败", res.status, json.code, json);
  }
  return json.data;
}

/**
 * 下载二进制（PDF / docx）。返回 Blob。
 */
export async function downloadBlob(
  path: string,
  query?: RequestOptions["query"],
): Promise<{ blob: Blob; filename?: string }> {
  const url = buildUrl(path, query);
  const res = await fetch(url, { headers: { ...authHeaders() } });
  if (!res.ok) {
    const text = await res.text();
    throw new ApiError(`API ${res.status}: ${text}`, res.status, undefined, text);
  }
  const blob = await res.blob();
  const cd = res.headers.get("Content-Disposition") ?? "";
  const filename =
    decodeURIComponent(cd.match(/filename\*=UTF-8''([^;]+)/)?.[1] ?? "") ||
    cd.match(/filename="([^"]+)"/)?.[1];
  return { blob, filename };
}

/**
 * 拉取纯文本（document preview / markdown report）。
 */
export async function getText(
  path: string,
  query?: RequestOptions["query"],
): Promise<string> {
  const url = buildUrl(path, query);
  const res = await fetch(url, { headers: { ...authHeaders() } });
  if (!res.ok) {
    const text = await res.text();
    throw new ApiError(`API ${res.status}: ${text}`, res.status, undefined, text);
  }
  return res.text();
}

/**
 * 触发浏览器下载（封装 downloadBlob → anchor click）。
 */
export async function triggerDownload(
  path: string,
  query?: RequestOptions["query"],
  fallbackName = "download",
): Promise<void> {
  const { blob, filename } = await downloadBlob(path, query);
  const objectUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objectUrl;
  a.download = filename || fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objectUrl);
}

/* ============================================================
 * SSE 流式封装
 * ============================================================ */

export interface SseEvent {
  /** event: round_completed 解析后；默认 "message" */
  event: string;
  /** data: {...} 解析后的对象，若 JSON 失败返回原始字符串 */
  data: unknown;
}

export interface SseHandlers {
  onEvent: (e: SseEvent) => void;
  onError?: (err: unknown) => void;
  onEnd?: () => void;
}

/**
 * 启动一次 SSE 流。返回 abort 函数。
 *
 * 用法：
 *   const abort = sseStream("/projects/xxx/extract/stream", { ... }, {
 *     onEvent: (e) => { ... },
 *     onError: (err) => { ... },
 *     onEnd:   () => { ... },
 *   });
 *   // 需要时调用 abort()
 */
export function sseStream(
  path: string,
  body: unknown,
  handlers: SseHandlers,
): () => void {
  const url = buildUrl(path);
  const controller = new AbortController();
  const headers: Record<string, string> = {
    Accept: "text/event-stream",
    "Content-Type": "application/json",
    ...authHeaders(),
  };

  fetch(url, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
    signal: controller.signal,
  })
    .then(async (res) => {
      if (!res.ok || !res.body) {
        const text = await res.text().catch(() => "");
        throw new ApiError(`API ${res.status}: ${text}`, res.status);
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        // SSE 帧以双换行分隔
        let idx;
        while ((idx = buffer.indexOf("\n\n")) >= 0) {
          const frame = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          parseFrame(frame, handlers);
        }
      }
      // flush 残余
      if (buffer.trim()) parseFrame(buffer, handlers);
      handlers.onEnd?.();
    })
    .catch((err) => {
      if ((err as Error)?.name === "AbortError") {
        handlers.onEnd?.();
        return;
      }
      handlers.onError?.(err);
    });

  return () => controller.abort();
}

function parseFrame(frame: string, handlers: SseHandlers): void {
  let event = "message";
  let dataLines: string[] = [];
  for (const rawLine of frame.split("\n")) {
    const line = rawLine.trimEnd();
    if (!line) continue;
    if (line.startsWith(":")) continue; // SSE 注释
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trim());
    }
  }
  if (!dataLines.length) return;
  const raw = dataLines.join("\n");
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    data = raw;
  }
  handlers.onEvent({ event, data });
}
