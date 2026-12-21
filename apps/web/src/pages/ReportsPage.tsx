import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQueries, useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowUpRight,
  Download,
  FileText,
  Loader2,
  RefreshCw,
  Search,
} from "lucide-react";
import { api, type Project, type ReportItem } from "@/lib/api";
import { toastApiError } from "@/lib/errors";
import { formatDate } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const REPORT_TYPE_LABEL: Record<string, string> = {
  simple: "简要报告",
  detailed: "详细报告",
};

function reportStatus(status: string): { label: string; tone: "ok" | "busy" | "fail" | "idle" } {
  const s = status.toLowerCase();
  if (["completed", "complete", "done", "ready", "generated", "success", "succeeded"].includes(s)) {
    return { label: "已完成", tone: "ok" };
  }
  if (["pending", "queued", "running", "generating", "processing", "in_progress"].includes(s)) {
    return { label: "生成中", tone: "busy" };
  }
  if (["failed", "error", "cancelled", "canceled"].includes(s)) {
    return { label: "生成失败", tone: "fail" };
  }
  return { label: status || "已记录", tone: "idle" };
}

function StatusChip({ report }: { report: ReportItem }) {
  const { label, tone } = reportStatus(report.status);
  return (
    <span
      className={
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-sm border px-2 py-0.5 text-[11px] font-medium " +
        (tone === "ok"
          ? "border-border bg-muted text-foreground"
          : tone === "busy"
            ? "border-primary/30 bg-brand-soft text-primary"
            : tone === "fail"
              ? "border-warning/40 bg-warning-soft text-warning"
              : "border-border bg-card text-muted-foreground")
      }
    >
      {tone === "ok" && <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-primary" />}
      {tone === "busy" && <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />}
      {tone === "fail" && <AlertTriangle className="h-3 w-3" aria-hidden="true" />}
      {label}
    </span>
  );
}

function StatCell({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="min-w-0 px-4 py-4 sm:px-5">
      <dt className="text-[11.5px] text-muted-foreground">{label}</dt>
      <dd className="mt-1.5 flex flex-wrap items-baseline gap-x-2">
        <span className="bp-num text-[26px] font-semibold leading-none text-foreground">{value}</span>
        {hint && <span className="text-[11px] text-muted-foreground">{hint}</span>}
      </dd>
    </div>
  );
}

interface ReportRow {
  report: ReportItem;
  project: Project;
}

export default function ReportsPage() {
  const [keyword, setKeyword] = useState("");

  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: () => api.listProjects(),
    staleTime: 30_000,
    retry: 1,
  });
  const projects = useMemo(() => projectsQuery.data ?? [], [projectsQuery.data]);

  const reportQueries = useQueries({
    queries: projects.map((p) => ({
      queryKey: ["reports", "all", p.id],
      queryFn: () => api.listReports(p.id),
      enabled: !!p.id,
      staleTime: 30_000,
      retry: 1,
    })),
  });

  const reportsLoading = projectsQuery.isLoading || reportQueries.some((q) => q.isLoading);
  const reportsFetching = projectsQuery.isFetching || reportQueries.some((q) => q.isFetching);
  const failedProjects = projects.filter((_, i) => reportQueries[i]?.isError);

  const rows = useMemo<ReportRow[]>(() => {
    const out: ReportRow[] = [];
    projects.forEach((project, i) => {
      const items = reportQueries[i]?.data ?? [];
      items.forEach((report) => out.push({ report, project }));
    });
    return out.sort((a, b) => {
      const ta = new Date(b.report.updated_at || b.report.created_at || 0).getTime();
      const tb = new Date(a.report.updated_at || a.report.created_at || 0).getTime();
      return ta - tb;
    });
  }, [projects, reportQueries]);

  const filteredRows = useMemo(() => {
    const q = keyword.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter(({ report, project }) =>
      [report.title, report.report_type, report.status, project.name, project.code]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(q)),
    );
  }, [rows, keyword]);

  const stats = useMemo(() => {
    const completed = rows.filter((r) => reportStatus(r.report.status).tone === "ok").length;
    const busy = rows.filter((r) => reportStatus(r.report.status).tone === "busy").length;
    const latest = rows.reduce((acc, r) => {
      const t = new Date(r.report.updated_at || r.report.created_at || 0).getTime();
      return t > acc ? t : acc;
    }, 0);
    const withReports = new Set(rows.map((r) => r.project.id)).size;
    return {
      total: rows.length,
      completed,
      busy,
      withReports,
      latest: latest ? formatDate(new Date(latest).toISOString()) : "—",
    };
  }, [rows]);

  const retryAll = () => {
    projectsQuery.refetch();
    reportQueries.forEach((q) => {
      if (q.isError) q.refetch();
    });
  };

  const exportReport = async (row: ReportRow) => {
    try {
      await api.downloadReport(row.project.id, row.report.id, "md");
    } catch (err) {
      toastApiError(err, "报告导出失败");
    }
  };

  return (
    <div className="min-h-full bg-background">
      <div className="mx-auto w-full max-w-[1420px] px-5 pb-14 pt-6 sm:px-8 lg:px-10 lg:pt-8">
        {/* Header */}
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
          <div className="min-w-0">
            <p className="bp-kicker flex items-center gap-2">
              <span aria-hidden="true" className="h-px w-5 bg-primary" />
              Decision assets · Reports
            </p>
            <h1 className="mt-2 text-[28px] font-semibold leading-tight tracking-[-0.01em] sm:text-[32px]">
              报告中心
            </h1>
            <p className="mt-2 max-w-2xl text-[14px] leading-relaxed text-muted-foreground">
              汇集各项目的推演报告。按项目查看状态与更新时间，进入项目继续研读、对话追问或导出。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={retryAll}
              disabled={reportsFetching}
              className="h-9 rounded-md bg-card"
            >
              <RefreshCw className={`mr-1.5 h-3.5 w-3.5 ${reportsFetching ? "animate-spin" : ""}`} aria-hidden="true" />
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

        {/* Stats — white data sheet */}
        {!projectsQuery.isError && (
          <dl className="bp-card mt-6 grid grid-cols-2 gap-px overflow-hidden bg-border p-0 lg:grid-cols-4">
            <div className="bg-card">
              <StatCell label="报告总数" value={reportsLoading ? "—" : String(stats.total)} hint="份" />
            </div>
            <div className="bg-card">
              <StatCell label="已完成" value={reportsLoading ? "—" : String(stats.completed)} hint="份" />
            </div>
            <div className="bg-card">
              <StatCell label="生成中" value={reportsLoading ? "—" : String(stats.busy)} hint="份" />
            </div>
            <div className="bg-card">
              <StatCell label="最近更新" value={reportsLoading ? "—" : stats.latest} />
            </div>
          </dl>
        )}

        {/* Toolbar */}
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
              placeholder="搜索报告标题、项目名称或编号"
              aria-label="搜索报告"
              className="hide-search-cancel h-10 rounded-md bg-card pl-9 text-[13px]"
            />
          </div>
          <p className="text-[12px] text-muted-foreground" role="status" aria-live="polite">
            {reportsLoading
              ? "正在读取各项目的报告…"
              : `共 ${filteredRows.length} 份报告，来自 ${stats.withReports} 个项目`}
          </p>
        </div>

        {/* Error (project list) */}
        {projectsQuery.isError ? (
          <div className="bp-card mt-5 flex flex-wrap items-start gap-4 border-warning/40 p-5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-warning-soft text-warning">
              <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <h2 className="text-[15px] font-semibold">报告数据没有加载出来</h2>
              <p className="mt-1 text-[13px] leading-relaxed text-muted-foreground">
                项目列表读取失败，请检查连接后重试。
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={() => projectsQuery.refetch()} className="h-9 rounded-md bg-card">
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              重新加载
            </Button>
          </div>
        ) : reportsLoading ? (
          <div className="mt-5 space-y-2.5" aria-hidden="true">
            <div role="status" className="sr-only">正在加载报告列表…</div>
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="bp-card flex items-center gap-4 p-4">
                <div className="h-9 w-9 animate-pulse rounded-md bg-muted" />
                <div className="flex-1 space-y-2">
                  <div className="h-3 w-1/3 animate-pulse rounded-sm bg-muted" />
                  <div className="h-2.5 w-1/2 animate-pulse rounded-sm bg-muted/70" />
                </div>
                <div className="h-6 w-16 animate-pulse rounded-sm bg-muted" />
              </div>
            ))}
          </div>
        ) : (
          <>
            {/* Per-project read failures stay visible, one row each */}
            {failedProjects.length > 0 && (
              <div className="bp-card mt-5 border-warning/40 p-4" role="alert">
                <div className="flex flex-wrap items-center gap-2">
                  <AlertTriangle className="h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
                  <p className="text-[13px] font-medium">
                    {failedProjects.length} 个项目的报告暂时未能读取
                  </p>
                  <button
                    type="button"
                    onClick={retryAll}
                    className="ml-auto inline-flex items-center gap-1 rounded-sm px-2 py-1 text-[12px] text-primary hover:bg-accent"
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    重试全部
                  </button>
                </div>
                <ul className="mt-2 space-y-1.5">
                  {failedProjects.map((p) => (
                    <li key={p.id} className="flex flex-wrap items-center gap-2 text-[12.5px] text-muted-foreground">
                      <span className="font-mono text-[11px] text-muted-foreground">{p.code}</span>
                      <span className="truncate">{p.name}</span>
                      <button
                        type="button"
                        onClick={() => reportQueries[projects.indexOf(p)]?.refetch()}
                        className="ml-auto shrink-0 rounded-sm px-2 py-0.5 text-[12px] text-primary hover:bg-accent"
                        aria-label={`重试读取 ${p.name} 的报告`}
                      >
                        重试
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {rows.length === 0 && failedProjects.length === 0 ? (
              projects.length === 0 ? (
                <div className="bp-card mt-5 flex flex-col items-center px-6 py-14 text-center">
                  <span className="flex h-12 w-12 items-center justify-center rounded-lg bg-brand-soft text-primary">
                    <FileText className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h2 className="mt-4 text-[18px] font-semibold">还没有项目</h2>
                  <p className="mt-2 max-w-md text-[13.5px] leading-relaxed text-muted-foreground">
                    创建第一个项目后，推演生成的报告会汇总到这里，随时回看与导出。
                  </p>
                  <Button asChild className="mt-5 h-10 rounded-md">
                    <Link to="/projects">创建项目</Link>
                  </Button>
                </div>
              ) : (
                <div className="bp-card mt-5 flex flex-col items-center px-6 py-14 text-center">
                  <span className="flex h-12 w-12 items-center justify-center rounded-lg bg-brand-soft text-primary">
                    <FileText className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h2 className="mt-4 text-[18px] font-semibold">还没有推演报告</h2>
                  <p className="mt-2 max-w-md text-[13.5px] leading-relaxed text-muted-foreground">
                    选择一个项目，在「报告」页生成简要或详细报告，即可在这里集中查看与导出。
                  </p>
                  <Button asChild className="mt-5 h-10 rounded-md">
                    <Link to="/projects">前往项目总览</Link>
                  </Button>
                </div>
              )
            ) : filteredRows.length === 0 ? (
              <div className="bp-card mt-5 px-6 py-12 text-center">
                <h2 className="text-[16px] font-semibold">没有匹配「{keyword}」的报告</h2>
                <p className="mt-2 text-[13px] text-muted-foreground">换一个关键词，或清空搜索查看全部报告。</p>
                <Button variant="outline" className="mt-4 h-9 rounded-md bg-card" onClick={() => setKeyword("")}>
                  清空搜索
                </Button>
              </div>
            ) : (
              <div className="bp-card mt-5 overflow-hidden">
                {/* column header */}
                <div className="hidden grid-cols-[minmax(0,1.35fr)_minmax(0,0.9fr)_120px_150px] gap-4 border-b border-border bg-muted/60 px-5 py-2.5 text-[11px] font-medium uppercase tracking-[0.06em] text-muted-foreground md:grid">
                  <span>报告 / 所属项目</span>
                  <span>类型与状态</span>
                  <span>更新时间</span>
                  <span className="text-right">操作</span>
                </div>
                <ul className="divide-y divide-border">
                  {filteredRows.map((row) => (
                    <li
                      key={`${row.project.id}-${row.report.id}`}
                      className="grid gap-3 px-4 py-4 transition-colors hover:bg-muted/40 sm:px-5 md:grid-cols-[minmax(0,1.35fr)_minmax(0,0.9fr)_120px_150px] md:items-center md:gap-4"
                    >
                      <div className="flex min-w-0 items-start gap-3">
                        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-brand-soft text-primary">
                          <FileText className="h-4 w-4" aria-hidden="true" />
                        </span>
                        <div className="min-w-0">
                          <Link
                            to={`/projects/${row.project.id}?tab=reports`}
                            className="line-clamp-2 text-[14px] font-medium leading-snug text-foreground hover:text-primary"
                          >
                            {row.report.title || "未命名报告"}
                          </Link>
                          <p className="mt-1 truncate text-[12px] text-muted-foreground">
                            <span className="font-mono text-[11px]">{row.project.code}</span>
                            <span aria-hidden="true"> · </span>
                            {row.project.name}
                          </p>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-sm border border-border bg-card px-2 py-0.5 text-[11px] text-muted-foreground">
                          {REPORT_TYPE_LABEL[row.report.report_type] ?? row.report.report_type}
                        </span>
                        <StatusChip report={row.report} />
                      </div>

                      <span className="font-mono text-[11.5px] text-muted-foreground">
                        {formatDate(row.report.updated_at || row.report.created_at)}
                      </span>

                      <div className="flex flex-wrap items-center gap-1.5 md:justify-end">
                        <Button asChild size="sm" variant="outline" className="h-8 rounded-md bg-card px-2.5 text-[12px]">
                          <Link to={`/projects/${row.project.id}?tab=reports`}>查看报告</Link>
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="h-8 rounded-md px-2 text-[12px] text-muted-foreground hover:text-foreground"
                          onClick={() => exportReport(row)}
                          aria-label={`导出报告 ${row.report.title || ""}`}
                        >
                          <Download className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                          导出
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
