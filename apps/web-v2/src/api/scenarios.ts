/**
 * 场景控制面接口。
 * 端点：/api/v1/scenarios/* 与 /scenarios/{id}/{roles|rules|interactions|graph-policies|report-templates}
 */

import { request } from "./client";
import type {
  ScenarioDefinition,
  ScenarioCreateRequest,
  ScenarioUpdateRequest,
  ScenarioValidateResponse,
  ScenarioPublishResponse,
  ScenarioRoleTemplate,
  ScenarioRule,
  ScenarioInteractionTemplate,
  ScenarioGraphPolicy,
  ScenarioReportTemplate,
  ScenarioSubResourceCreateRequest,
  ID,
} from "./types";

/* ============ 场景主体 ============ */

export const listScenarios = (enabledOnly = false) =>
  request<ScenarioDefinition[]>("GET", "/scenarios", {
    query: enabledOnly ? { enabled: true } : undefined,
  });

export const getScenario = (scenarioId: ID) =>
  request<ScenarioDefinition>("GET", `/scenarios/${scenarioId}`);

export const createScenario = (payload: ScenarioCreateRequest) =>
  request<ScenarioDefinition>("POST", "/scenarios", { body: payload });

export const updateScenario = (scenarioId: ID, payload: ScenarioUpdateRequest) =>
  request<ScenarioDefinition>("PATCH", `/scenarios/${scenarioId}`, { body: payload });

export const deleteScenario = (scenarioId: ID) =>
  request<{ scenario_id: string; status: string }>("DELETE", `/scenarios/${scenarioId}`);

export const validateScenario = (scenarioId: ID) =>
  request<ScenarioValidateResponse>("GET", `/scenarios/${scenarioId}/validate`);

export const publishScenario = (scenarioId: ID) =>
  request<ScenarioPublishResponse>("POST", `/scenarios/${scenarioId}/publish`);

/* ============ 子资源（5 类，每类 4 个 CRUD） ============ */

/** 角色模板 */
export const listRoles = (scenarioId: ID) =>
  request<ScenarioRoleTemplate[]>("GET", `/scenarios/${scenarioId}/roles`);

export const createRole = (scenarioId: ID, payload: ScenarioSubResourceCreateRequest) =>
  request<ScenarioRoleTemplate>("POST", `/scenarios/${scenarioId}/roles`, { body: payload });

export const updateRole = (scenarioId: ID, roleId: ID, payload: ScenarioSubResourceCreateRequest) =>
  request<ScenarioRoleTemplate>("PATCH", `/scenarios/${scenarioId}/roles/${roleId}`, {
    body: payload,
  });

export const deleteRole = (scenarioId: ID, roleId: ID) =>
  request<{ id: string; status: string }>("DELETE", `/scenarios/${scenarioId}/roles/${roleId}`);

/** 规则配置 */
export const listRules = (scenarioId: ID) =>
  request<ScenarioRule[]>("GET", `/scenarios/${scenarioId}/rules`);

export const createRule = (scenarioId: ID, payload: ScenarioSubResourceCreateRequest) =>
  request<ScenarioRule>("POST", `/scenarios/${scenarioId}/rules`, { body: payload });

export const updateRule = (scenarioId: ID, ruleId: ID, payload: ScenarioSubResourceCreateRequest) =>
  request<ScenarioRule>("PATCH", `/scenarios/${scenarioId}/rules/${ruleId}`, { body: payload });

export const deleteRule = (scenarioId: ID, ruleId: ID) =>
  request<{ id: string; status: string }>("DELETE", `/scenarios/${scenarioId}/rules/${ruleId}`);

/** 互动模板 */
export const listInteractions = (scenarioId: ID) =>
  request<ScenarioInteractionTemplate[]>("GET", `/scenarios/${scenarioId}/interactions`);

export const createInteraction = (
  scenarioId: ID,
  payload: ScenarioSubResourceCreateRequest,
) =>
  request<ScenarioInteractionTemplate>("POST", `/scenarios/${scenarioId}/interactions`, {
    body: payload,
  });

export const updateInteraction = (
  scenarioId: ID,
  interactionId: ID,
  payload: ScenarioSubResourceCreateRequest,
) =>
  request<ScenarioInteractionTemplate>(
    "PATCH",
    `/scenarios/${scenarioId}/interactions/${interactionId}`,
    { body: payload },
  );

export const deleteInteraction = (scenarioId: ID, interactionId: ID) =>
  request<{ id: string; status: string }>(
    "DELETE",
    `/scenarios/${scenarioId}/interactions/${interactionId}`,
  );

/** 图谱策略 */
export const listGraphPolicies = (scenarioId: ID) =>
  request<ScenarioGraphPolicy[]>("GET", `/scenarios/${scenarioId}/graph-policies`);

export const createGraphPolicy = (
  scenarioId: ID,
  payload: ScenarioSubResourceCreateRequest,
) =>
  request<ScenarioGraphPolicy>("POST", `/scenarios/${scenarioId}/graph-policies`, {
    body: payload,
  });

export const updateGraphPolicy = (
  scenarioId: ID,
  policyId: ID,
  payload: ScenarioSubResourceCreateRequest,
) =>
  request<ScenarioGraphPolicy>(
    "PATCH",
    `/scenarios/${scenarioId}/graph-policies/${policyId}`,
    { body: payload },
  );

export const deleteGraphPolicy = (scenarioId: ID, policyId: ID) =>
  request<{ id: string; status: string }>(
    "DELETE",
    `/scenarios/${scenarioId}/graph-policies/${policyId}`,
  );

/** 报告模板 */
export const listReportTemplates = (scenarioId: ID) =>
  request<ScenarioReportTemplate[]>("GET", `/scenarios/${scenarioId}/report-templates`);

export const createReportTemplate = (
  scenarioId: ID,
  payload: ScenarioSubResourceCreateRequest,
) =>
  request<ScenarioReportTemplate>("POST", `/scenarios/${scenarioId}/report-templates`, {
    body: payload,
  });

export const updateReportTemplate = (
  scenarioId: ID,
  templateId: ID,
  payload: ScenarioSubResourceCreateRequest,
) =>
  request<ScenarioReportTemplate>(
    "PATCH",
    `/scenarios/${scenarioId}/report-templates/${templateId}`,
    { body: payload },
  );

export const deleteReportTemplate = (scenarioId: ID, templateId: ID) =>
  request<{ id: string; status: string }>(
    "DELETE",
    `/scenarios/${scenarioId}/report-templates/${templateId}`,
  );
