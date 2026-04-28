/**
 * 报告、问答（含流式）、下载接口。
 * 端点：/api/v1/projects/{pid}/reports/*
 */

import { request, getText, triggerDownload, sseStream, type SseHandlers } from "./client";
import type {
  ReportItem,
  ReportCreateRequest,
  ReportCreateResponse,
  ReportChatRequest,
  ReportChatResponse,
  ID,
} from "./types";

export const listReports = (projectId: ID) =>
  request<ReportItem[]>("GET", `/projects/${projectId}/reports`);

export const getReport = (projectId: ID, reportId: ID) =>
  request<ReportItem>("GET", `/projects/${projectId}/reports/${reportId}`);

export const createReport = (projectId: ID, payload: ReportCreateRequest) =>
  request<ReportCreateResponse>("POST", `/projects/${projectId}/reports`, { body: payload });

/* ============ 问答 ============ */

/** 阻塞式问答（兼容） */
export const chatReport = (projectId: ID, reportId: ID, payload: ReportChatRequest) =>
  request<ReportChatResponse>(
    "POST",
    `/projects/${projectId}/reports/${reportId}/chat`,
    { body: payload },
  );

/**
 * 流式问答（推荐）。事件：
 *   token  — 增量回答（data.delta 或 string）
 *   done   — 携带 citations / source_method
 *   error  — 错误
 */
export const chatReportStream = (
  projectId: ID,
  reportId: ID,
  payload: ReportChatRequest,
  handlers: SseHandlers,
) =>
  sseStream(
    `/projects/${projectId}/reports/${reportId}/chat/stream`,
    payload,
    handlers,
  );

/* ============ 下载 ============ */

/** 拉取 markdown 文本（不走统一 ApiResponse） */
export const getReportMarkdown = (projectId: ID, reportId: ID) =>
  getText(`/projects/${projectId}/reports/${reportId}/download`, { format: "md" });

/** 触发浏览器下载（md / pdf / json） */
export const downloadReport = (
  projectId: ID,
  reportId: ID,
  format: "md" | "pdf" | "json" = "md",
  fallbackName = "report",
) =>
  triggerDownload(
    `/projects/${projectId}/reports/${reportId}/download`,
    { format },
    `${fallbackName}.${format}`,
  );
