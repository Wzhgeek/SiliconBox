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

export function useGraph(pid: string) {
  return useQuery({
    queryKey: queryKeys.graph.all(pid),
    queryFn: () => api.getGraph(pid),
    enabled: !!pid,
  });
}

export function useTimeline(pid: string) {
  return useQuery({
    queryKey: queryKeys.timeline.all(pid),
    queryFn: () => api.getTimeline(pid),
    enabled: !!pid,
  });
}

export function useSimulationRuns(pid: string) {
  return useQuery({
    queryKey: queryKeys.simulationRuns.all(pid),
    queryFn: () => api.listSimulations(pid),
    enabled: !!pid,
  });
}

export function useReports(pid: string) {
  return useQuery({
    queryKey: queryKeys.reports.all(pid),
    queryFn: () => api.listReports(pid),
    enabled: !!pid,
  });
}
