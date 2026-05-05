import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { queryKeys } from "@/lib/query-client";

export function useProject(pid: string) {
  return useQuery({
    queryKey: queryKeys.projects.detail(pid),
    queryFn: () => api.getProject(pid),
    enabled: !!pid,
  });
}

export function useDocuments(pid: string) {
  return useQuery({
    queryKey: queryKeys.documents.all(pid),
    queryFn: () => api.listDocuments(pid),
    enabled: !!pid,
  });
}

export function useEntities(pid: string) {
  return useQuery({
    queryKey: queryKeys.entities.all(pid),
    queryFn: () => api.listEntities(pid),
    enabled: !!pid,
  });
}

export function useAgents(pid: string) {
  return useQuery({
    queryKey: queryKeys.agents.all(pid),
    queryFn: () => api.listAgents(pid),
    enabled: !!pid,
  });
}

/**
 * 以下 query 支持按需 enabled：进入项目详情页时不必立即拉取全部数据，
 * 只在对应 Tab 被激活后才发起请求，降低首屏并发量和不必要流量。
 * 未传 enabled 时保持向后兼容（默认开启）。
 */

export function useGraph(pid: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.graph.all(pid),
    queryFn: () => api.getGraph(pid),
    enabled: !!pid && enabled,
  });
}

export function useTimeline(pid: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.timeline.all(pid),
    queryFn: () => api.getTimeline(pid),
    enabled: !!pid && enabled,
  });
}

export function useSimulationRuns(pid: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.simulationRuns.all(pid),
    queryFn: () => api.listSimulations(pid),
    enabled: !!pid && enabled,
  });
}

export function useReports(pid: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.reports.all(pid),
    queryFn: () => api.listReports(pid),
    enabled: !!pid && enabled,
  });
}
