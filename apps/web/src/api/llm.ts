/**
 * LLM 控制面接口。
 * 端点：/api/v1/llm/*
 */

import { request } from "./client";
import type {
  LlmProvider,
  LlmProviderCreateRequest,
  LlmProviderUpdateRequest,
  LlmModel,
  LlmModelCreateRequest,
  LlmModelUpdateRequest,
  ModelCatalogItem,
  DiscoverModelsRequest,
  DiscoverModelsResponse,
  SyncModelsResponse,
  ConnectivityTestResponse,
  LlmRoutingPolicy,
  LlmRoutingPolicyCreateRequest,
  LlmRoutingPolicyUpdateRequest,
  LlmRoutingCandidate,
  LlmRoutingCandidateCreateRequest,
  LlmRoutingCandidateUpdateRequest,
  LlmResolveResult,
  LlmResolvePreviewRequest,
  LlmTaskType,
  LlmMode,
  ID,
} from "./types";

/* ============ Provider ============ */

export const listProviders = () => request<LlmProvider[]>("GET", "/llm/providers");

export const getProvider = (providerId: ID) =>
  request<LlmProvider>("GET", `/llm/providers/${providerId}`);

export const createProvider = (payload: LlmProviderCreateRequest) =>
  request<LlmProvider>("POST", "/llm/providers", { body: payload });

export const updateProvider = (providerId: ID, payload: LlmProviderUpdateRequest) =>
  request<LlmProvider>("PATCH", `/llm/providers/${providerId}`, { body: payload });

export const deleteProvider = (providerId: ID) =>
  request<{ provider_id: string; status: string }>("DELETE", `/llm/providers/${providerId}`);

export const discoverProviderModels = (providerId: ID, payload: DiscoverModelsRequest = {}) =>
  request<DiscoverModelsResponse>(
    "POST",
    `/llm/providers/${providerId}/discover-models`,
    { body: payload },
  );

export const syncProviderModels = (providerId: ID) =>
  request<SyncModelsResponse>("POST", `/llm/providers/${providerId}/sync-models`);

/* ============ Model ============ */

export const listModels = () => request<LlmModel[]>("GET", "/llm/models");

export const getModel = (modelId: ID) => request<LlmModel>("GET", `/llm/models/${modelId}`);

export const createModel = (payload: LlmModelCreateRequest) =>
  request<LlmModel>("POST", "/llm/models", { body: payload });

export const updateModel = (modelId: ID, payload: LlmModelUpdateRequest) =>
  request<LlmModel>("PATCH", `/llm/models/${modelId}`, { body: payload });

export const deleteModel = (modelId: ID) =>
  request<{ model_id: string; status: string }>("DELETE", `/llm/models/${modelId}`);

export const testModelConnectivity = (modelId: ID) =>
  request<ConnectivityTestResponse>("POST", `/llm/models/${modelId}/connectivity-test`);

/** 上游模型目录（按 provider 过滤） */
export const listModelCatalog = (providerId?: ID) =>
  request<ModelCatalogItem[]>("GET", "/llm/model-catalog", {
    query: providerId ? { provider_id: providerId } : undefined,
  });

/* ============ Routing Policy ============ */

export const listRoutingPolicies = (filters?: {
  task_type?: LlmTaskType;
  mode?: LlmMode;
  project_id?: ID;
}) =>
  request<LlmRoutingPolicy[]>("GET", "/llm/routing-policies", {
    query: filters as Record<string, string | undefined>,
  });

export const createRoutingPolicy = (payload: LlmRoutingPolicyCreateRequest) =>
  request<LlmRoutingPolicy>("POST", "/llm/routing-policies", { body: payload });

export const updateRoutingPolicy = (policyId: ID, payload: LlmRoutingPolicyUpdateRequest) =>
  request<LlmRoutingPolicy>("PATCH", `/llm/routing-policies/${policyId}`, { body: payload });

export const deleteRoutingPolicy = (policyId: ID) =>
  request<{ policy_id: string; status: string }>("DELETE", `/llm/routing-policies/${policyId}`);

/* ============ Routing Candidate ============ */

export const listRoutingCandidates = (policyId: ID) =>
  request<LlmRoutingCandidate[]>("GET", "/llm/routing-candidates", {
    query: { policy_id: policyId },
  });

export const createRoutingCandidate = (payload: LlmRoutingCandidateCreateRequest) =>
  request<LlmRoutingCandidate>("POST", "/llm/routing-candidates", { body: payload });

export const updateRoutingCandidate = (
  candidateId: ID,
  payload: LlmRoutingCandidateUpdateRequest,
) =>
  request<LlmRoutingCandidate>("PATCH", `/llm/routing-candidates/${candidateId}`, {
    body: payload,
  });

export const deleteRoutingCandidate = (candidateId: ID) =>
  request<{ candidate_id: string; status: string }>(
    "DELETE",
    `/llm/routing-candidates/${candidateId}`,
  );

/* ============ Resolve（路由解析） ============ */

/** 当前命中策略 */
export const resolveRouting = (filters: {
  task_type: LlmTaskType;
  mode?: LlmMode;
  project_id?: ID;
}) =>
  request<LlmResolveResult>("GET", "/llm/resolve", {
    query: filters as Record<string, string | undefined>,
  });

/** 路由解析模拟（可包含 disabled） */
export const resolveRoutingPreview = (payload: LlmResolvePreviewRequest) =>
  request<LlmResolveResult>("POST", "/llm/resolve-preview", { body: payload });
