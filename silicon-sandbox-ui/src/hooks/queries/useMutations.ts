import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { queryKeys } from "@/lib/query-client";

export function useImportDemo(pid: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.importDemo(pid),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.documents.all(pid) });
    },
  });
}

export function useDeleteDocument(pid: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) => api.deleteDocument(pid, documentId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.documents.all(pid) });
    },
  });
}

export function useDeleteSimulation(pid: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (runId: string) => api.deleteSimulation(pid, runId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.simulationRuns.all(pid) });
    },
  });
}

export function useUpdateAgent(pid: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ agentId, payload }: { agentId: string; payload: Record<string, unknown> }) =>
      api.updateAgent(pid, agentId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.agents.all(pid) });
    },
  });
}

export function useCreateReport(pid: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Record<string, unknown>) => api.createReport(pid, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.reports.all(pid) });
    },
  });
}

/** Invalidate all project-related queries for the given project */
export function useInvalidateProject(pid: string) {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: queryKeys.projects.detail(pid) });
    qc.invalidateQueries({ queryKey: queryKeys.documents.all(pid) });
    qc.invalidateQueries({ queryKey: queryKeys.entities.all(pid) });
    qc.invalidateQueries({ queryKey: queryKeys.agents.all(pid) });
    qc.invalidateQueries({ queryKey: queryKeys.graph.all(pid) });
    qc.invalidateQueries({ queryKey: queryKeys.timeline.all(pid) });
    qc.invalidateQueries({ queryKey: queryKeys.simulationRuns.all(pid) });
    qc.invalidateQueries({ queryKey: queryKeys.reports.all(pid) });
  };
}
