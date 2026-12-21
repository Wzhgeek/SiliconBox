import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQueries, useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowUpRight,
  Factory,
  Network,
  RefreshCw,
  Search,
} from "lucide-react";
import { api, type GraphData, type Project } from "@/lib/api";
import { cn } from "@/lib/utils";
import { scenarioTypeLabel } from "@/components/project/constants";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const MAX_TOP_TYPES = 4;

interface TypeCount {
  type: string;
  count: number;
}

function nodeTypeCounts(graph: GraphData | undefined): TypeCount[] {
  if (!graph?.nodes?.length) return [];
  const counts = new Map<string, number>();
  graph.nodes.forEach((n) => {
    const key = n.type || "未分类";
    counts.set(key, (counts.get(key) ?? 0) + 1);
  });
  return Array.from(counts.entries())
    .map(([type, count]) => ({ type, count }))
    .sort((a, b) => b.count - a.count || a.type.localeCompare(b.type));
}

function StatCell({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="min-w-0 bg-card px-4 py-4 sm:px-5">
      <dt className="text-[11.5px] text-muted-foreground">{label}</dt>
      <dd className="mt-1.5 flex flex-wrap items-baseline gap-x-2">
        <span className="bp-num text-[26px] font-semibold leading-none text-foreground">{value}</span>
        {hint && <span className="text-[11px] text-muted-foreground">{hint}</span>}
      </dd>
    </div>
  );
}

function GraphCard({
  project,
  graph,
  loading,
  isError,
  fetching,
  onRetry,
}: {
  project: Project;
  graph: GraphData | undefined;
  loading: boolean;
  isError: boolean;
  fetching: boolean;
  onRetry: () => void;
}) {
  const counts = nodeTypeCounts(graph);
  const top = counts.slice(0, MAX_TOP_TYPES);
  const maxCount = top[0]?.count ?? 1;
  const nodeCount = graph?.nodes?.length ?? 0;
  const edgeCount = graph?.edges?.length ?? 0;

  return (
    <article className="bp-card flex min-w-0 flex-col p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-mono text-[11px] uppercase tracking-[0.1em] text-primary">{project.code}</p>
          <h2 className="mt-1.5 line-clamp-2 text-[17px] font-semibold leading-snug tracking-[-0.005em]">
            <Link to={`/projects/${project.id}`} className="hover:text-primary">
              {project.name}
            </Link>
          </h2>
          <p className="mt-1 text-[11px] text-muted-foreground">{scenarioTypeLabel(project.scenario_type)}</p>
        </div>
        <span
          className={cn(
            "inline-flex shrink-0 items-center gap-1.5 rounded-sm border px-2 py-0.5 text-[11px] font-medium",
            isError
              ? "border-warning/40 bg-warning-soft text-warning"
              : nodeCount > 0
                ? "border-primary/25 bg-brand-soft text-primary"
                : "border-border bg-muted text-muted-foreground",
          )}
        >
          {isError ? (
            <AlertTriangle className="h-3 w-3" aria-hidden="true" />
          ) : (
            <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
          )}
          {isError ? "读取失败" : loading ? "读取中" : nodeCount > 0 ? "已建图谱" : "暂无图谱"}
        </span>
      </div>

      {isError ? (
        <div className="mt-4 rounded-md border border-warning/30 bg-warning-soft/60 p-3">
          <p className="text-[12.5px] leading-relaxed text-foreground">该项目的图谱数据暂时没有读取出来。</p>
          <button
            type="button"
            onClick={onRetry}
            disabled={fetching}
            className="mt-2 inline-flex items-center gap-1 rounded-sm px-1.5 py-0.5 text-[12px] font-medium text-primary hover:bg-card disabled:opacity-60"
          >
            <RefreshCw className={cn("h-3.5 w-3.5", fetching && "animate-spin")} aria-hidden="true" />
            重试读取
          </button>
        </div>
      ) : loading ? (
        <div className="mt-4 space-y-3" aria-hidden="true">
          <div className="grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-border">
            <div className="h-[68px] animate-pulse bg-muted" />
            <div className="h-[68px] animate-pulse bg-muted" />
          </div>
          <div className="h-2.5 w-2/3 animate-pulse rounded-sm bg-muted" />
          <div className="h-2.5 w-1/2 animate-pulse rounded-sm bg-muted/70" />
        </div>
      ) : nodeCount === 0 ? (
        <div className="mt-4 rounded-md border border-dashed border-border bg-muted/40 px-3 py-4">
          <p className="text-[12.5px] leading-relaxed text-muted-foreground">
            这个项目还没有可展示的图谱。在项目里上传材料并提取实体与关系，图谱会自动汇总到这里。
          </p>
          <Link
            to={`/projects/${project.id}?tab=graph`}
            className="mt-2 inline-flex items-center gap-1 text-[12.5px] font-medium text-primary hover:underline"
          >
            前往项目图谱
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      ) : (
        <>
          <dl className="mt-4 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-border">
            <div className="bg-card px-3 py-3">
              <dt className="text-[11px] text-muted-foreground">实体节点</dt>
              <dd className="bp-num mt-1 text-[24px] font-semibold leading-none">{nodeCount}</dd>
            </div>
            <div className="bg-card px-3 py-3">
              <dt className="text-[11px] text-muted-foreground">关系边</dt>
              <dd className="bp-num mt-1 text-[24px] font-semibold leading-none">{edgeCount}</dd>
            </div>
          </dl>

          {top.length > 0 && (
            <div className="mt-4">
              <p className="text-[11px] font-medium text-muted-foreground">主要实体类型</p>
              <ul className="mt-2 space-y-2">
                {top.map((t) => (
                  <li key={t.type} className="grid grid-cols-[minmax(0,92px)_minmax(0,1fr)_36px] items-center gap-2.5">
                    <span className="truncate text-[12px] text-foreground" title={t.type}>
                      {t.type}
                    </span>
                    <span
                      className="block h-1.5 overflow-hidden rounded-full bg-muted"
                      role="img"
                      aria-label={`${t.type} ${t.count} 个`}
                    >
                      <span
                        className="block h-full rounded-full bg-primary"
                        style={{ width: `${Math.max(6, Math.round((t.count / maxCount) * 100))}%` }}
                      />
                    </span>
                    <span className="bp-num text-right text-[12px] text-muted-foreground">{t.count}</span>
                  </li>
                ))}
              </ul>
              {counts.length > MAX_TOP_TYPES && (
                <p className="mt-1.5 text-[11px] text-muted-foreground">
                  另有 {counts.length - MAX_TOP_TYPES} 种类型，进入图谱查看全部。
                </p>
              )}
            </div>
          )}
        </>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-border pt-4">
        <Button asChild size="sm" className="h-8 rounded-md px-3 text-[12px]">
          <Link to={`/projects/${project.id}?tab=graph`}>
            <Network className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
            查看图谱
          </Link>
        </Button>
        {project.scenario_type === "industrial_delivery" ? (
          <Button asChild size="sm" variant="outline" className="h-8 rounded-md bg-card px-3 text-[12px]">
            <Link to={`/projects/${project.id}/industry`}>
              <Factory className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              工业推演链路
            </Link>
          </Button>
        ) : null}
        <span className="ml-auto font-mono text-[10px] uppercase tracking-[0.1em] text-muted-foreground">
          {graph?.stats && Object.keys(graph.stats).length > 0
            ? Object.entries(graph.stats)
                .slice(0, 2)
                .map(([k, v]) => `${k} ${v}`)
                .join(" · ")
            : ""}
        </span>
      </div>
    </article>
  );
}

export default function GraphPage() {
  const [keyword, setKeyword] = useState("");

  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: () => api.listProjects(),
    staleTime: 30_000,
    retry: 1,
  });
  const projects = useMemo(() => projectsQuery.data ?? [], [projectsQuery.data]);

  const graphQueries = useQueries({
    queries: projects.map((p) => ({
      queryKey: ["graph", p.id],
      queryFn: () => api.getGraph(p.id),
      enabled: !!p.id,
      staleTime: 30_000,
      retry: 1,
    })),
  });

  const graphsLoading = projectsQuery.isLoading || graphQueries.some((q) => q.isLoading);
  const anyFetching = projectsQuery.isFetching || graphQueries.some((q) => q.isFetching);

  const filtered = useMemo(() => {
    const q = keyword.trim().toLowerCase();
    if (!q) return projects;
    return projects.filter((p) =>
      [p.name, p.code, p.description ?? "", p.scenario_type].some((v) => v.toLowerCase().includes(q)),
    );
  }, [projects, keyword]);

  const stats = useMemo(() => {
    let nodes = 0;
    let edges = 0;
    let built = 0;
    graphQueries.forEach((q) => {
      if (q.data) {
        nodes += q.data.nodes?.length ?? 0;
        edges += q.data.edges?.length ?? 0;
        if ((q.data.nodes?.length ?? 0) > 0) built += 1;
      }
    });
    return { nodes, edges, built };
  }, [graphQueries]);

  const retryAll = () => {
    projectsQuery.refetch();
    graphQueries.forEach((q) => {
      if (q.isError) q.refetch();
    });
  };

  return (
    <div className="min-h-full bg-blueprint">
      <div className="mx-auto w-full max-w-[1420px] px-5 pb-14 pt-6 sm:px-8 lg:px-10 lg:pt-8">
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
          <div className="min-w-0">
            <p className="bp-kicker flex items-center gap-2">
              <span aria-hidden="true" className="h-px w-5 bg-primary" />
              Decision assets · Graph
            </p>
            <h1 className="mt-2 text-[28px] font-semibold leading-tight tracking-[-0.01em] sm:text-[32px]">
              图谱洞察
            </h1>
            <p className="mt-2 max-w-2xl text-[14px] leading-relaxed text-muted-foreground">
              横向查看各项目的实体与关系网络：节点规模、关系密度与主要实体类型，一键进入项目图谱或工业链路。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={retryAll}
              disabled={anyFetching}
              className="h-9 rounded-md bg-card"
            >
              <RefreshCw className={cn("mr-1.5 h-3.5 w-3.5", anyFetching && "animate-spin")} aria-hidden="true" />
              刷新
            </Button>
            <Button asChild size="sm" className="h-9 rounded-md">
              <Link to="/projects">
                前往项目总览
                <ArrowUpRight className="ml-1 h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </div>
        </div>

        {!projectsQuery.isError && (
          <dl className="bp-card mt-6 grid grid-cols-2 gap-px overflow-hidden bg-border p-0 lg:grid-cols-4">
            <StatCell label="项目总数" value={projectsQuery.isLoading ? "—" : String(projects.length)} hint="个" />
            <StatCell label="已建图谱" value={graphsLoading ? "—" : String(stats.built)} hint="个项目" />
            <StatCell label="实体节点" value={graphsLoading ? "—" : stats.nodes.toLocaleString("zh-CN")} hint="个" />
            <StatCell label="关系边" value={graphsLoading ? "—" : stats.edges.toLocaleString("zh-CN")} hint="条" />
          </dl>
        )}

        <div className="mt-6 flex flex-wrap items-center gap-3">
          <div className="relative w-full sm:max-w-[340px]">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              type="search"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              placeholder="搜索项目名称、编号或描述"
              aria-label="搜索图谱项目"
              className="hide-search-cancel h-10 rounded-md border-border bg-card pl-9 text-[13px]"
            />
          </div>
          <p className="text-[12px] text-muted-foreground" role="status" aria-live="polite">
            {graphsLoading ? "正在读取各项目的图谱概览…" : `${filtered.length} 个项目`}
          </p>
        </div>

        {projectsQuery.isError ? (
          <div className="bp-card mt-5 flex flex-wrap items-start gap-4 border-warning/40 p-5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-warning-soft text-warning">
              <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <h2 className="text-[15px] font-semibold">图谱概览没有加载出来</h2>
              <p className="mt-1 text-[13px] leading-relaxed text-muted-foreground">项目列表读取失败，请检查连接后重试。</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => projectsQuery.refetch()} className="h-9 rounded-md bg-card">
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              重新加载
            </Button>
          </div>
        ) : projectsQuery.isLoading ? (
          <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-hidden="true">
            <div role="status" className="sr-only">正在加载图谱概览…</div>
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="bp-card p-5">
                <div className="h-2.5 w-16 animate-pulse rounded-sm bg-muted" />
                <div className="mt-3 h-5 w-3/4 animate-pulse rounded-sm bg-muted" />
                <div className="mt-4 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-border">
                  <div className="h-[68px] animate-pulse bg-muted" />
                  <div className="h-[68px] animate-pulse bg-muted" />
                </div>
                <div className="mt-4 h-2.5 w-1/2 animate-pulse rounded-sm bg-muted/70" />
              </div>
            ))}
          </div>
        ) : projects.length === 0 ? (
          <div className="bp-card mt-5 flex flex-col items-center px-6 py-14 text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-lg bg-brand-soft text-primary">
              <Network className="h-5 w-5" aria-hidden="true" />
            </span>
            <h2 className="mt-4 text-[18px] font-semibold">还没有可查看的项目</h2>
            <p className="mt-2 max-w-md text-[13.5px] leading-relaxed text-muted-foreground">
              创建项目并上传材料，提取出的实体与关系会在这里形成一张可回看的图谱。
            </p>
            <Button asChild className="mt-5 h-10 rounded-md">
              <Link to="/projects">前往项目总览</Link>
            </Button>
          </div>
        ) : filtered.length === 0 ? (
          <div className="bp-card mt-5 px-6 py-12 text-center">
            <h2 className="text-[16px] font-semibold">没有匹配「{keyword}」的项目</h2>
            <p className="mt-2 text-[13px] text-muted-foreground">换一个关键词，或清空搜索查看全部项目。</p>
            <Button variant="outline" className="mt-4 h-9 rounded-md bg-card" onClick={() => setKeyword("")}>
              清空搜索
            </Button>
          </div>
        ) : (
          <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {filtered.map((project) => {
              const idx = projects.indexOf(project);
              const q = graphQueries[idx];
              return (
                <GraphCard
                  key={project.id}
                  project={project}
                  graph={q?.data}
                  loading={!!q?.isLoading}
                  isError={!!q?.isError}
                  fetching={!!q?.isFetching}
                  onRetry={() => q?.refetch()}
                />
              );
            })}
          </div>
        )}

        <p className="mt-6 text-[11.5px] leading-relaxed text-muted-foreground">
          图谱数据来自各项目的实体与关系记录；进入项目后可查看来源材料、节点详情与时间线。
        </p>
      </div>
    </div>
  );
}
