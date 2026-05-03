import { toast } from "sonner";

/**
 * 统一 API 错误解析与展示工具。
 *
 * 项目里后端抛错格式为 `API 400: {"detail":"..."}` 或 `Upload 500: ...` 等，
 * 过去大量代码直接 `toast.error(String(e))`，把 `"API 400: {\"detail\":\"...\"}"`
 * 原封不动塞给用户。这里把它解析成 { message, hint }，再交给 toast 展示。
 *
 * 同时提供 `formatApiError(e, prefix?)` 用于 `upStep({status:"error", message})`
 * 这种不直接弹 toast 但需要字符串的场景。
 */

/** 已解析的 API 错误结构 */
export interface ParsedError {
  /** 简短主消息，可直接作为 toast 标题 */
  message: string;
  /** 来自后端 JSON 的 detail 字段（如有） */
  detail?: string;
  /** HTTP 状态码（如能识别） */
  httpStatus?: number;
  /** 面向用户的建议操作提示（根据状态码映射） */
  hint?: string;
  /** 原始错误字符串，调试时可用 */
  raw: string;
}

/** HTTP 状态码 → 建议动作（中文） */
const STATUS_HINTS: Record<number, string> = {
  400: "请求参数不合法，检查输入后重试",
  401: "未登录或登录已过期，请重新登录",
  403: "没有权限执行该操作",
  404: "资源不存在，可能已被删除",
  409: "资源冲突，可能已存在同名记录",
  413: "文件过大，请分批上传",
  422: "数据格式校验未通过，请对照提示修正",
  429: "请求过于频繁，请稍后再试",
  500: "服务器内部错误，请稍后重试或联系管理员",
  502: "网关错误，后端服务可能未启动",
  503: "服务暂时不可用",
  504: "请求超时，后端处理时间过长",
};

/** 识别 api.ts 抛错的前缀：API / Upload / Download / Simulation SSE / extract/stream */
const PREFIX_RE = /^(?:API|Upload|Download|Simulation SSE|extract\/stream)\s+(\d{3}):\s*([\s\S]*)$/;

/**
 * 解析任意错误对象（通常来自 catch (e)）为结构化 ParsedError。
 * 不抛异常：若无法识别则退化为 { message: raw }。
 */
export function parseApiError(e: unknown): ParsedError {
  const raw = e instanceof Error ? e.message : String(e);

  // 1. 识别 "API 400: {body}" 前缀
  let httpStatus: number | undefined;
  let body = raw;
  const m = raw.match(PREFIX_RE);
  if (m) {
    httpStatus = Number(m[1]);
    body = m[2];
  }

  // 2. body 若是 JSON 且含 detail / message 字段，提取出来
  let detail: string | undefined;
  const trimmed = body.trim();
  if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
    try {
      const j = JSON.parse(trimmed) as unknown;
      if (j && typeof j === "object") {
        const rec = j as Record<string, unknown>;
        if (typeof rec.detail === "string") {
          detail = rec.detail;
        } else if (Array.isArray(rec.detail)) {
          // FastAPI validation error: [{ loc, msg, type }, ...]
          detail = rec.detail
            .map((x) => {
              if (typeof x === "string") return x;
              if (x && typeof x === "object") {
                const r = x as Record<string, unknown>;
                const msg = typeof r.msg === "string" ? r.msg : "";
                const loc = Array.isArray(r.loc) ? r.loc.join(".") : "";
                return loc ? `${loc}: ${msg}` : msg;
              }
              return JSON.stringify(x);
            })
            .filter(Boolean)
            .join("; ");
        } else if (typeof rec.message === "string") {
          detail = rec.message;
        }
      }
    } catch {
      /* body 不是 JSON，保持 detail = undefined */
    }
  }

  const message = (detail && detail.trim()) || body || raw;
  const hint = httpStatus ? STATUS_HINTS[httpStatus] : undefined;

  return { message, detail, httpStatus, hint, raw };
}

/**
 * 解析错误并弹出友好 toast。替代 `toast.error(String(e))`。
 * @param e       原始错误
 * @param prefix  可选前缀（如 "下载失败"、"仿真失败"）
 * @returns       解析结果，便于调用方再做日志 / 上报
 */
export function toastApiError(e: unknown, prefix?: string): ParsedError {
  const parsed = parseApiError(e);
  const title = prefix ? `${prefix}：${parsed.message}` : parsed.message;
  if (parsed.hint) {
    toast.error(title, { description: parsed.hint });
  } else {
    toast.error(title);
  }
  return parsed;
}

/**
 * 只格式化为字符串，不触发 toast。
 * 适用于 upStep({ status: "error", message: formatApiError(e, "抽取失败") }) 场景。
 */
export function formatApiError(e: unknown, prefix?: string): string {
  const parsed = parseApiError(e);
  return prefix ? `${prefix}：${parsed.message}` : parsed.message;
}
