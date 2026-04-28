/**
 * Agent 管理接口。端点：/api/v1/projects/{pid}/agents/*
 */

import { request } from "./client";
import type {
  AgentItem,
  AgentInitRequest,
  AgentInitResponse,
  AgentCreateRequest,
  AgentUpdateRequest,
  AgentDetailResponse,
  AgentMemoryResponse,
  AgentSessionsResponse,
  ID,
} from "./types";

/** 一键初始化（基于已抽取 entities/relationships/timeline） */
export const initAgents = (projectId: ID, payload: AgentInitRequest = {}) =>
  request<AgentInitResponse>("POST", `/projects/${projectId}/agents/init`, { body: payload });

export const listAgents = (projectId: ID) =>
  request<AgentItem[]>("GET", `/projects/${projectId}/agents`);

export const getAgentDetail = (projectId: ID, agentId: ID) =>
  request<AgentDetailResponse>("GET", `/projects/${projectId}/agents/${agentId}`);

export const createAgent = (projectId: ID, payload: AgentCreateRequest) =>
  request<AgentItem>("POST", `/projects/${projectId}/agents`, { body: payload });

export const updateAgent = (projectId: ID, agentId: ID, payload: AgentUpdateRequest) =>
  request<AgentItem>("PATCH", `/projects/${projectId}/agents/${agentId}`, { body: payload });

export const deleteAgent = (projectId: ID, agentId: ID) =>
  request<{ agent_id: string; status: string }>(
    "DELETE",
    `/projects/${projectId}/agents/${agentId}`,
  );

export const getAgentMemory = (projectId: ID, agentId: ID) =>
  request<AgentMemoryResponse>("GET", `/projects/${projectId}/agents/${agentId}/memory`);

export const getAgentSessions = (projectId: ID, agentId: ID) =>
  request<AgentSessionsResponse>("GET", `/projects/${projectId}/agents/${agentId}/sessions`);
