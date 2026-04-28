/**
 * Silicon Sandbox API 客户端 — 统一入口。
 *
 * 推荐用法（命名空间式）：
 *   import * as api from "@/api";
 *   const projects = await api.projects.listProjects();
 *
 * 或具名导入：
 *   import { listProjects, ApiError } from "@/api";
 *
 * 类型也从这里导出：
 *   import type { ProjectItem, SimulationRunItem } from "@/api";
 */

// 基础设施
export * from "./client";

// 类型
export * from "./types";

// 业务模块（命名空间分组导出）
import * as projectsModule from "./projects";
import * as agentsModule from "./agents";
import * as simulationsModule from "./simulations";
import * as reportsModule from "./reports";
import * as scenariosModule from "./scenarios";
import * as llmModule from "./llm";
import * as observabilityModule from "./observability";

export const projects = projectsModule;
export const agents = agentsModule;
export const simulations = simulationsModule;
export const reports = reportsModule;
export const scenarios = scenariosModule;
export const llm = llmModule;
export const observability = observabilityModule;

// 同时支持 from "@/api/projects" 直接导入（已通过各 module 自己 export 实现）
