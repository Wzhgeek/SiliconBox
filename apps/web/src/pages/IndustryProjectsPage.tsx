import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUpRight,
  Briefcase,
  Factory,
  GitBranch,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Waypoints,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";

const CAPABILITIES = [
  {
    icon: <Waypoints className="h-4 w-4" aria-hidden="true" />,
    title: "链路核算",
    desc: "节点库存、可用量与可交付量逐级汇总，缺口定位到具体节点。",
  },
  {
    icon: <GitBranch className="h-4 w-4" aria-hidden="true" />,
    title: "方案比较",
    desc: "A / B / C 多方案并排对比可交付、缺口与增量费用，并给出推荐依据。",
  },
  {
    icon: <ShieldCheck className="h-4 w-4" aria-hidden="true" />,
    title: "规则复核",
    desc: "逐条校验约束与假设，记录每次复核结果，并沉淀为规则报告。",
  },
];

/**
 * `/industry` — 工业推演决策工作台的项目选择器。
 * 不创建草稿、不改项目数据；只列出项目并进入 `/projects/{id}/industry`。
 */
export default function IndustryProjectsPage() {
  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
  });
  const projects = useMemo(
    () => (projectsQuery.data ?? []).filter((project) => project.scenario_type === "industrial_delivery"),
    [projectsQuery.data],
  );

  return (
    <div className="min-h-full bg-blueprint">
      <div className="mx-auto w-full max-w-[1320px] px-5 pb-14 pt-6 sm:px-8 lg:px-10 lg:pt-8">
        <header className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="min-w-0">
            <p className="bp-kicker flex flex-wrap items-center gap-2">
              <span aria-hidden="true" className="h-px w-5 bg-primary" />
              Industry · 工业推演
            </p>
            <h1 className="mt-2 text-[28px] font-semibold leading-tight tracking-[-0.01em] sm:text-[32px]">
              交付链路，一屏推演
            </h1>
            <p className="mt-2 max-w-2xl text-[14px] leading-relaxed text-muted-foreground">
              选择一个项目进入决策工作台：沿交付链路核算库存、产能与缺口，并排比较干预方案，
              查看规则复核结论与推荐依据，再把推演结果沉淀为可导出的报告。
            </p>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            <Button asChild variant="outline" className="h-10 rounded-md bg-card px-3.5 text-[13px]">
              <Link to="/projects">
                <Briefcase className="mr-1.5 h-4 w-4" aria-hidden="true" />
                项目总览
              </Link>
            </Button>
            <Button asChild className="h-10 rounded-md px-3.5 text-[13px]">
              <Link to="/scenarios">
                场景库
                <ArrowUpRight className="ml-1.5 h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </div>
        </header>

        <ul
          className="bp-card mt-6 grid gap-px overflow-hidden bg-border p-0 sm:grid-cols-3"
          aria-label="工作台能力"
        >
          {CAPABILITIES.map((c) => (
            <li key={c.title} className="min-w-0 bg-card px-4 py-4 sm:px-5">
              <div className="flex items-center gap-2.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-md bg-brand-soft text-primary">
                  {c.icon}
                </span>
                <h2 className="text-[14px] font-semibold">{c.title}</h2>
              </div>
              <p className="mt-2 text-[12.5px] leading-relaxed text-muted-foreground">{c.desc}</p>
            </li>
          ))}
        </ul>

        <div className="mt-8 flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-muted-foreground">
              Workspace · 选择项目
            </p>
            <h2 className="mt-1 text-[18px] font-semibold tracking-[-0.005em]">进入一个项目的工业推演</h2>
          </div>
          {projects.length > 0 ? (
            <span className="shrink-0 font-mono text-[11px] text-muted-foreground">共 {projects.length} 个项目</span>
          ) : null}
        </div>

        {projectsQuery.isLoading ? (
          <div className="bp-card mt-4 py-16" role="status" aria-live="polite">
            <div className="flex items-center justify-center gap-2 text-[12.5px] text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              正在加载项目列表…
            </div>
          </div>
        ) : projectsQuery.isError ? (
          <div className="bp-card mt-4 border-warning/40 p-6">
            <h2 className="text-[20px] font-semibold">项目列表加载失败</h2>
            <p role="alert" className="mt-2 text-[12.5px] leading-relaxed text-warning">
              {projectsQuery.error instanceof Error && projectsQuery.error.message
                ? projectsQuery.error.message
                : "发生了未知错误，请稍后重试。"}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button
                type="button"
                onClick={() => {
                  void projectsQuery.refetch();
                }}
                className="h-9 rounded-md px-4 text-[12.5px]"
              >
                <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                重试
              </Button>
              <Button asChild variant="outline" className="h-9 rounded-md bg-card px-3 text-[12.5px]">
                <Link to="/projects">
                  <ArrowRight className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                  前往项目总览
                </Link>
              </Button>
            </div>
          </div>
        ) : projects.length === 0 ? (
          <div className="bp-card mt-4 px-6 py-12 text-center">
            <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-lg bg-brand-soft text-primary">
              <Factory className="h-5 w-5" aria-hidden="true" />
            </span>
            <h2 className="mt-3 text-[22px] font-semibold">还没有可推演的项目</h2>
            <p className="mx-auto mt-2 max-w-md text-[13px] leading-relaxed text-muted-foreground">
              工业推演工作台挂在项目之下。请先在“项目总览”创建一个项目，再回到这里选择它进入决策工作台。
            </p>
            <Button asChild className="mt-5 h-10 rounded-md px-4 text-[13px]">
              <Link to="/projects">
                前往项目总览
                <ArrowRight className="ml-1.5 h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
          </div>
        ) : (
          <ul className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {projects.map((p) => (
              <li key={p.id} className="min-w-0">
                <Link
                  to={`/projects/${p.id}/industry`}
                  className="bp-card group flex h-full flex-col p-5 transition-colors hover:border-primary/45 focus-visible:outline-offset-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-mono text-[10.5px] uppercase tracking-[0.1em] text-primary">
                      {p.code || p.id.slice(0, 8)}
                    </span>
                    <span className="shrink-0 rounded-sm border border-border bg-muted px-1.5 py-0.5 text-[10.5px] text-muted-foreground">
                      {p.status || "—"}
                    </span>
                  </div>
                  <h3 className="mt-2 text-[18px] font-semibold leading-snug tracking-[-0.01em] text-foreground">
                    {p.name}
                  </h3>
                  {p.description ? (
                    <p className="mt-1.5 line-clamp-2 flex-1 text-[12.5px] leading-relaxed text-muted-foreground">
                      {p.description}
                    </p>
                  ) : (
                    <p className="mt-1.5 flex-1 text-[12.5px] leading-relaxed text-muted-foreground">
                      进入工作台查看交付链路与推演方案
                    </p>
                  )}
                  <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted-foreground">
                    <span>场景：{p.scenario_type || "—"}</span>
                    {p.updated_at ? <span>更新于 {formatDate(p.updated_at)}</span> : null}
                  </div>
                  <span className="mt-4 inline-flex items-center gap-1.5 border-t border-border pt-3 text-[12.5px] font-medium text-primary">
                    <Factory className="h-3.5 w-3.5" aria-hidden="true" />
                    进入工业推演工作台
                    <ArrowRight
                      className="ml-auto h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
