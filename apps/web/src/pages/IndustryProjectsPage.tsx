import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Briefcase,
  Factory,
  Loader2,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { Project } from "@/lib/api";
import { formatDate } from "@/lib/utils";

/**
 * `/industry` — 工业推演决策工作台的项目选择器。
 * 不创建草稿、不改项目数据；只列出项目并进入 `/projects/{id}/industry`。
 */
export default function IndustryProjectsPage() {
  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
  });
  const projects: Project[] = projectsQuery.data ?? [];

  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 py-6 sm:px-8 sm:py-9 lg:px-10">
      <header className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <p className="editorial-kicker flex flex-wrap items-center gap-2.5">
            <span aria-hidden="true" className="h-px w-6 bg-brand" />
            Industry · 工业推演决策工作台
          </p>
          <h1 className="mt-3 font-serif text-[32px] font-semibold leading-[1.15] tracking-[-0.02em] sm:text-[38px]">
            工业推演
          </h1>
          <p className="mt-2 max-w-2xl text-[13.5px] leading-relaxed text-muted-foreground">
            选择一个项目进入决策工作台：从合成场景草稿、字段假设与冻结快照开始，比较 A / B / C 三案，运行规则复核，人工采纳后登记实际结果并导出规则报告。
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Button
            asChild
            variant="outline"
            className="h-10 rounded-md border-border bg-card px-3.5 text-[13px] shadow-none"
          >
            <Link to="/projects">
              <Briefcase className="mr-1.5 h-4 w-4" aria-hidden="true" />
              全部项目
            </Link>
          </Button>
        </div>
      </header>

      <section
        aria-label="演练边界声明"
        className="mt-6 rounded-lg border border-amber-500/35 bg-amber-500/[0.06] px-4 py-3.5 sm:px-5"
      >
        <div className="flex items-start gap-3">
          <ShieldAlert
            className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400"
            aria-hidden="true"
          />
          <div className="min-w-0 text-[12.5px] leading-relaxed">
            <p className="font-medium text-foreground">
              规则 / 假设下的演练，不是采购单、调拨单或客户承诺；合成数据仅用于方法验证。
            </p>
            <p className="mt-1 text-muted-foreground">
              工作台主流程固定为规则推演与规则复核：当前页面不接入 AI 复核，也不会生成模型撰写的报告；不会自动下单或对外承诺。
            </p>
          </div>
        </div>
      </section>

      <div className="mt-8 flex items-center justify-between gap-3">
        <h2 className="text-[13px] font-medium">选择项目</h2>
        {projects.length > 0 ? (
          <span className="font-mono text-[11px] text-muted-foreground">共 {projects.length} 个项目</span>
        ) : null}
      </div>

      {projectsQuery.isLoading ? (
        <div className="mt-4 rounded-xl border border-border bg-card py-16">
          <div className="flex items-center justify-center gap-2 text-[12.5px] text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            正在加载项目列表…
          </div>
        </div>
      ) : projectsQuery.isError ? (
        <div className="mt-4 rounded-xl border border-rose-500/30 bg-card p-6">
          <h2 className="font-serif text-[20px] font-semibold">项目列表加载失败</h2>
          <p
            role="alert"
            className="mt-2 text-[12.5px] leading-relaxed text-rose-700 dark:text-rose-300"
          >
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
            <Button asChild variant="outline" className="h-9 rounded-md px-3 text-[12.5px]">
              <Link to="/projects">
                <ArrowRight className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                前往项目列表
              </Link>
            </Button>
          </div>
        </div>
      ) : projects.length === 0 ? (
        <div className="mt-4 rounded-xl border border-dashed border-border bg-card px-6 py-12 text-center">
          <Factory className="mx-auto h-8 w-8 text-muted-foreground/60" aria-hidden="true" />
          <h2 className="mt-3 font-serif text-[22px] font-semibold">还没有可推演的项目</h2>
          <p className="mx-auto mt-2 max-w-md text-[13px] leading-relaxed text-muted-foreground">
            工业推演工作台挂在项目之下。请先在“项目”页创建一个项目，再回到这里选择它进入决策工作台。
          </p>
          <Button asChild className="mt-5 h-10 rounded-md px-4 text-[13px]">
            <Link to="/projects">
              前往项目列表
              <ArrowRight className="ml-1.5 h-4 w-4" aria-hidden="true" />
            </Link>
          </Button>
        </div>
      ) : (
        <ul className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {projects.map((p) => (
            <li key={p.id} className="min-w-0">
              <Link
                to={`/projects/${p.id}/industry`}
                className="group flex h-full flex-col rounded-lg border border-border bg-card p-4 transition-colors hover:border-brand/50 hover:bg-brand/[0.03] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand"
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted-foreground">
                    {p.code || p.id.slice(0, 8)}
                  </span>
                  <span className="shrink-0 rounded border border-border px-1.5 py-0.5 text-[10px] text-muted-foreground">
                    {p.status || "—"}
                  </span>
                </div>
                <h3 className="mt-2 font-serif text-[19px] font-semibold leading-snug tracking-[-0.01em] text-foreground">
                  {p.name}
                </h3>
                {p.description ? (
                  <p className="mt-1.5 line-clamp-2 text-[12px] leading-relaxed text-muted-foreground">
                    {p.description}
                  </p>
                ) : (
                  <p className="mt-1.5 text-[12px] leading-relaxed text-muted-foreground">
                    暂无项目描述
                  </p>
                )}
                <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted-foreground">
                  <span>场景：{p.scenario_type || "—"}</span>
                  {p.updated_at ? <span>更新于 {formatDate(p.updated_at)}</span> : null}
                </div>
                <span className="mt-4 inline-flex items-center gap-1.5 text-[12px] font-medium text-brand">
                  <Factory className="h-3.5 w-3.5" aria-hidden="true" />
                  进入工业推演 / 决策工作台
                  <ArrowRight
                    className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5"
                    aria-hidden="true"
                  />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
