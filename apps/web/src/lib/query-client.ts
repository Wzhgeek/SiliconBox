import { QueryClient } from "@tanstack/react-query";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,        // 30s — data is fresh for 30s before refetch
      gcTime: 10 * 60_000,      // 10min — keep inactive data in cache longer
      retry: 2,
      refetchOnWindowFocus: false,
      refetchOnMount: true,
      refetchOnReconnect: true,
    },
    mutations: {
      retry: 0,
    },
  },
});

/**
 * Query key factory — provides consistent, typed query keys
 * across the application for cache invalidation.
 */
export const queryKeys = {
  projects: {
    all: ["projects"] as const,
    detail: (id: string) => ["project", id] as const,
  },
  documents: {
    all: (pid: string) => ["documents", pid] as const,
  },
  entities: {
    all: (pid: string) => ["entities", pid] as const,
  },
  agents: {
    all: (pid: string) => ["agents", pid] as const,
    detail: (pid: string, aid: string) => ["agents", pid, aid] as const,
  },
  graph: {
    all: (pid: string) => ["graph", pid] as const,
    round: (pid: string, rid: string, rno: number) => ["graph", pid, rid, rno] as const,
  },
  timeline: {
    all: (pid: string) => ["timeline", pid] as const,
  },
  simulationRuns: {
    all: (pid: string) => ["simulationRuns", pid] as const,
    detail: (pid: string, rid: string) => ["simulationRun", pid, rid] as const,
  },
  reports: {
    all: (pid: string) => ["reports", pid] as const,
    detail: (pid: string, rid: string) => ["report", pid, rid] as const,
  },
} as const;
