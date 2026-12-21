import {
  useDeferredValue,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type MouseEvent,
} from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowUpRight,
  FolderPlus,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  SearchX,
  Trash2,
  X,
} from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import { confirm as confirmDialog } from "@/lib/confirm";
import { toastApiError } from "@/lib/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

/** Sentinel for "no filter" — Radix Select items cannot use an empty string. */
const ALL = "__all__";

const STATUS_LABELS: Record<string, string> = {
  draft: "草稿",
  active: "进行中",
  running: "推演中",
  completed: "已完成",
  paused: "已暂停",
  archived: "已归档",
};

function statusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status;
}

function isLiveStatus(status: string): boolean {
  return status === "active" || status === "running" || status === "completed";
}

function resolveTypeLabel(
  scenarioType: string,
  scenarios: Array<{ scenario_type: string; display_name?: string | null }>
): string {
  return (
    scenarios.find((s) => s.scenario_type === scenarioType)?.display_name ||
    scenarioType
  );
}

export default function ProjectsPage() {
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const {
    data: projects = [],
    isLoading,
    isError,
    error,
    refetch,
    isFetching,
  } = useQuery({
    queryKey: ["projects"],
    queryFn: () => api.listProjects(),
  });
  const { data: scenarios = [] } = useQuery({
    queryKey: ["scenarios"],
    queryFn: () => api.listScenarios(),
  });

  /* ── Create dialog ──────────────────────────────────────────────────── */
  const [open, setOpen] = useState<boolean>(
    () => searchParams.get("new") === "1"
  );
  const [form, setForm] = useState({
    name: "",
    scenario_type: "",
    description: "",
  });
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const nameInputRef = useRef<HTMLInputElement>(null);

  const scenarioOptions = useMemo(
    () =>
      scenarios
        .filter((item) => item.enabled)
        .map((item) => ({
          value: item.scenario_type,
          label: item.display_name || item.scenario_type,
        })),
    [scenarios]
  );

  useEffect(() => {
    if (!scenarioOptions.length) return;
    if (!scenarioOptions.some((item) => item.value === form.scenario_type)) {
      setForm((prev) => ({ ...prev, scenario_type: scenarioOptions[0].value }));
    }
  }, [scenarioOptions, form.scenario_type]);

  const clearNewParam = () => {
    if (!searchParams.has("new")) return;
    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete("new");
    setSearchParams(nextParams, { replace: true });
  };

  const openCreateDialog = () => {
    setCreateError(null);
    setOpen(true);
  };

  const handleOpenChange = (next: boolean) => {
    if (!next && creating) return;
    setOpen(next);
    if (!next) {
      setCreateError(null);
      clearNewParam();
    }
  };

  const handleCreate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = form.name.trim();
    if (!name || !form.scenario_type || creating) return;
    setCreating(true);
    setCreateError(null);
    try {
      await api.createProject({
        name,
        scenario_type: form.scenario_type,
        description: form.description.trim(),
      });
      setOpen(false);
      clearNewParam();
      setForm((prev) => ({
        name: "",
        scenario_type: prev.scenario_type,
        description: "",
      }));
      void queryClient.invalidateQueries({ queryKey: ["projects"] });
    } catch (err) {
      setCreateError(
        err instanceof Error && err.message
          ? err.message
          : "创建项目失败，请稍后重试。"
      );
      toastApiError(err, "创建项目失败");
    } finally {
      setCreating(false);
    }
  };

  /* ── Client-side search / filter / sort (purely derived from loaded rows) ── */
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);
  const [scenarioFilter, setScenarioFilter] = useState(ALL);
  const [statusFilter, setStatusFilter] = useState(ALL);
  const [sortBy, setSortBy] = useState<"updated" | "name">("updated");

  const scenarioFilterOptions = useMemo(() => {
    const seen = new Map<string, string>();
    for (const project of projects) {
      if (!seen.has(project.scenario_type)) {
        seen.set(
          project.scenario_type,
          resolveTypeLabel(project.scenario_type, scenarios)
        );
      }
    }
    return Array.from(seen, ([value, label]) => ({ value, label }));
  }, [projects, scenarios]);

  const statusFilterOptions = useMemo(() => {
    const seen = new Set<string>();
    const options: { value: string; label: string }[] = [];
    for (const project of projects) {
      if (!seen.has(project.status)) {
        seen.add(project.status);
        options.push({ value: project.status, label: statusLabel(project.status) });
      }
    }
    return options;
  }, [projects]);

  // Fall back to "all" if a previously chosen filter value no longer exists.
  const activeScenarioFilter =
    scenarioFilter !== ALL &&
    scenarioFilterOptions.some((option) => option.value === scenarioFilter)
      ? scenarioFilter
      : ALL;
  const activeStatusFilter =
    statusFilter !== ALL &&
    statusFilterOptions.some((option) => option.value === statusFilter)
      ? statusFilter
      : ALL;

  const normalizedSearch = deferredSearch.trim().toLowerCase();

  const filteredProjects = useMemo(() => {
    const list = projects.filter((project) => {
      if (
        activeScenarioFilter !== ALL &&
        project.scenario_type !== activeScenarioFilter
      ) {
        return false;
      }
      if (activeStatusFilter !== ALL && project.status !== activeStatusFilter) {
        return false;
      }
      if (!normalizedSearch) return true;
      const haystack = [
        project.name,
        project.description ?? "",
        project.code,
        project.status,
        statusLabel(project.status),
        project.scenario_type,
        resolveTypeLabel(project.scenario_type, scenarios),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(normalizedSearch);
    });

    if (sortBy === "name") {
      return [...list].sort((a, b) => a.name.localeCompare(b.name, "zh-CN"));
    }
    return [...list].sort(
      (a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at)
    );
  }, [
    projects,
    scenarios,
    activeScenarioFilter,
    activeStatusFilter,
    normalizedSearch,
    sortBy,
  ]);

  const hasActiveFilters =
    search.trim() !== "" ||
    activeScenarioFilter !== ALL ||
    activeStatusFilter !== ALL;

  const clearFilters = () => {
    setSearch("");
    setScenarioFilter(ALL);
    setStatusFilter(ALL);
  };

  /* ── Stats — derived only from loaded rows, never invented ──────────── */
  const stats = useMemo(() => {
    const scenarioTypes = new Set(projects.map((p) => p.scenario_type));
    let latest: string | null = null;
    let latestTime = -Infinity;
    for (const project of projects) {
      const time = Date.parse(project.updated_at);
      if (Number.isFinite(time) && time > latestTime) {
        latestTime = time;
        latest = project.updated_at;
      }
    }
    return {
      total: projects.length,
      shown: filteredProjects.length,
      scenarioCount: scenarioTypes.size,
      latest,
    };
  }, [projects, filteredProjects.length]);

  /* ── Selection & destructive actions ─────────────────────────────────── */
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>([]);
  const [batchDeleting, setBatchDeleting] = useState(false);

  const selectedSet = useMemo(
    () => new Set(selectedProjectIds),
    [selectedProjectIds]
  );
  const validSelectedIds = useMemo(
    () => projects.filter((p) => selectedSet.has(p.id)).map((p) => p.id),
    [projects, selectedSet]
  );

  const selectedVisibleCount = filteredProjects.filter((p) =>
    selectedSet.has(p.id)
  ).length;
  const allVisibleSelected =
    filteredProjects.length > 0 &&
    selectedVisibleCount === filteredProjects.length;
  const someVisibleSelected =
    selectedVisibleCount > 0 && !allVisibleSelected;
  const hiddenSelectedCount = validSelectedIds.length - selectedVisibleCount;

  const selectAllRef = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (selectAllRef.current) {
      selectAllRef.current.indeterminate = someVisibleSelected;
    }
  }, [someVisibleSelected]);

  const toggleSelectAllVisible = (checked: boolean) => {
    const visibleIds = filteredProjects.map((p) => p.id);
    setSelectedProjectIds((prev) =>
      checked
        ? Array.from(new Set([...prev, ...visibleIds]))
        : prev.filter((id) => !visibleIds.includes(id))
    );
  };

  const toggleSelectOne = (projectId: string, checked: boolean) => {
    setSelectedProjectIds((prev) => {
      if (checked) return Array.from(new Set([...prev, projectId]));
      return prev.filter((id) => id !== projectId);
    });
  };

  const handleDelete = async (
    event: MouseEvent<HTMLButtonElement>,
    id: string
  ) => {
    event.stopPropagation();
    const project = projects.find((p) => p.id === id);
    const ok = await confirmDialog({
      title: "确认删除项目？",
      description: project
        ? `将删除项目「${project.name}」及其关联的所有材料、图谱、角色、仿真历史与报告。删除后无法恢复。`
        : "删除后无法恢复。",
      danger: true,
      confirmText: "删除项目",
    });
    if (!ok) return;
    try {
      await api.deleteProject(id);
      setSelectedProjectIds((prev) => prev.filter((item) => item !== id));
      void queryClient.invalidateQueries({ queryKey: ["projects"] });
    } catch (err) {
      toastApiError(err, "删除项目失败");
    }
  };

  const handleBatchDelete = async () => {
    if (validSelectedIds.length === 0) return;
    const affectedNames = validSelectedIds
      .map((id) => projects.find((p) => p.id === id)?.name)
      .filter((name): name is string => Boolean(name));

    const ok = await confirmDialog({
      title: `确认批量删除 ${validSelectedIds.length} 个项目？`,
      description:
        "所选项目及其材料、图谱、角色、仿真历史与报告将全部删除，无法恢复。",
      affectedItems: affectedNames.length > 0 ? affectedNames : undefined,
      danger: true,
      confirmText: `确认删除 ${validSelectedIds.length} 个`,
      requireText: validSelectedIds.length >= 3 ? "DELETE" : undefined,
    });
    if (!ok) return;

    setBatchDeleting(true);
    try {
      for (const id of validSelectedIds) {
        await api.deleteProject(id);
      }
      setSelectedProjectIds((prev) =>
        prev.filter((id) => !validSelectedIds.includes(id))
      );
      void queryClient.invalidateQueries({ queryKey: ["projects"] });
    } catch (err) {
      toastApiError(err, "批量删除失败");
      // Some rows may already be deleted — refresh so the list reflects reality.
      void queryClient.invalidateQueries({ queryKey: ["projects"] });
    } finally {
      setBatchDeleting(false);
    }
  };

  const errorMessage =
    error instanceof Error && error.message
      ? error.message
      : "发生了未知错误，请稍后重试。";

  const statCells = [
    {
      label: "全部项目",
      value: String(stats.total).padStart(2, "0"),
      isDate: false,
    },
    {
      label: "当前结果",
      value: String(stats.shown).padStart(2, "0"),
      isDate: false,
    },
    {
      label: "涉及场景",
      value: String(stats.scenarioCount).padStart(2, "0"),
      isDate: false,
    },
    {
      label: "最近更新",
      value: stats.latest ? formatDate(stats.latest) : "—",
      isDate: true,
    },
  ];

  return (
    <div className="mx-auto w-full max-w-[1200px] px-5 py-7 sm:px-8 sm:py-9 lg:px-10 lg:py-10">
      {/* ── Page header ─────────────────────────────────────────────────── */}
      <header className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0">
          <p className="editorial-kicker flex items-center gap-2.5">
            <span aria-hidden="true" className="h-px w-6 bg-brand" />
            Projects · 推演档案
          </p>
          <h1 className="mt-3 font-serif text-[32px] font-semibold leading-[1.15] tracking-[-0.02em] sm:text-[38px]">
            项目
          </h1>
          <p className="mt-2 max-w-xl text-[13.5px] leading-relaxed text-muted-foreground">
            管理你的仿真推演项目。每个项目保留自己的材料、角色、分支与报告。
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Button
            asChild
            variant="outline"
            className="h-10 rounded-md border-border bg-card px-3.5 text-[13px] shadow-none"
          >
            <Link to="/scenarios">
              <Layers className="mr-1.5 h-4 w-4" aria-hidden="true" />
              场景模板
            </Link>
          </Button>
          <Button
            type="button"
            onClick={openCreateDialog}
            className="h-10 rounded-md px-4 text-[13px]"
          >
            <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
            新建项目
          </Button>
        </div>
      </header>

      {/* ── Stats (derived from the loaded list) ─────────────────────────── */}
      <dl className="mt-8 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-border bg-border lg:grid-cols-4">
        {statCells.map((cell) => (
          <div key={cell.label} className="min-w-0 bg-card px-4 py-4 sm:px-5">
            <dt className="editorial-kicker">{cell.label}</dt>
            <dd
              className={cn(
                "mt-2 truncate font-mono leading-none tracking-[-0.02em] tabular-nums text-foreground",
                cell.isDate
                  ? "text-[16px] sm:text-[21px]"
                  : "text-[24px]"
              )}
              title={cell.value}
            >
              {cell.value}
            </dd>
          </div>
        ))}
      </dl>

      {/* ── Search / filter toolbar ──────────────────────────────────────── */}
      <section aria-label="筛选与批量操作" className="mt-8">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="relative min-w-0 flex-1">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="搜索项目名称、编号、描述或场景…"
              aria-label="搜索项目"
              className="hide-search-cancel h-10 rounded-md border-border bg-card pl-9 pr-9 text-[13px] shadow-none"
            />
            {search !== "" && (
              <button
                type="button"
                onClick={() => setSearch("")}
                aria-label="清除搜索"
                className="absolute right-2.5 top-1/2 inline-flex h-6 w-6 -translate-y-1/2 items-center justify-center rounded-sm text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
          </div>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:flex lg:shrink-0 lg:items-center">
            <Select value={activeScenarioFilter} onValueChange={setScenarioFilter}>
              <SelectTrigger
                aria-label="按场景筛选"
                className="h-10 w-full min-w-0 rounded-md border-border bg-card px-3 text-[13px] shadow-none lg:w-[164px]"
              >
                <SelectValue placeholder="全部场景" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={ALL}>全部场景</SelectItem>
                {scenarioFilterOptions.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select value={activeStatusFilter} onValueChange={setStatusFilter}>
              <SelectTrigger
                aria-label="按状态筛选"
                className="h-10 w-full min-w-0 rounded-md border-border bg-card px-3 text-[13px] shadow-none lg:w-[152px]"
              >
                <SelectValue placeholder="全部状态" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={ALL}>全部状态</SelectItem>
                {statusFilterOptions.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select
              value={sortBy}
              onValueChange={(value) =>
                setSortBy(value === "name" ? "name" : "updated")
              }
            >
              <SelectTrigger
                aria-label="排序方式"
                className="col-span-2 h-10 w-full min-w-0 rounded-md border-border bg-card px-3 text-[13px] shadow-none sm:col-span-1 lg:w-[148px]"
              >
                <SelectValue placeholder="排序方式" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="updated">按最近更新</SelectItem>
                <SelectItem value="name">按名称排序</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        {/* Selection & batch actions bar */}
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 border-y border-border py-2.5">
          <label
            className={cn(
              "inline-flex items-center gap-2 text-[12.5px] text-muted-foreground",
              filteredProjects.length > 0 && "cursor-pointer"
            )}
          >
            <input
              ref={selectAllRef}
              type="checkbox"
              checked={allVisibleSelected}
              disabled={filteredProjects.length === 0}
              onChange={(e) => toggleSelectAllVisible(e.target.checked)}
              className="h-4 w-4 rounded border-border bg-background disabled:cursor-not-allowed disabled:opacity-40"
            />
            <span>
              全选当前结果
              {filteredProjects.length > 0 ? `（${filteredProjects.length}）` : ""}
            </span>
          </label>

          {validSelectedIds.length > 0 && (
            <span
              role="status"
              className="text-[12px] text-muted-foreground"
            >
              已选{" "}
              <span className="font-mono font-medium text-foreground">
                {validSelectedIds.length}
              </span>{" "}
              个项目
              {hiddenSelectedCount > 0
                ? `，其中 ${hiddenSelectedCount} 个不在当前结果中`
                : ""}
            </span>
          )}

          {isFetching && !isLoading && !isError && (
            <span className="inline-flex items-center gap-1.5 text-[11px] text-muted-foreground">
              <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
              刷新中
            </span>
          )}

          <div className="ml-auto flex flex-wrap items-center gap-3">
            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearFilters}
                className="text-[12px] text-brand underline decoration-brand/40 underline-offset-4 transition-colors hover:decoration-brand"
              >
                清除筛选
              </button>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={validSelectedIds.length === 0 || batchDeleting}
              onClick={() => {
                void handleBatchDelete();
              }}
              className="h-8 rounded-md border-border bg-transparent px-3 text-[12px] text-muted-foreground shadow-none hover:border-destructive/40 hover:bg-destructive/10 hover:text-destructive disabled:opacity-45"
            >
              {batchDeleting ? (
                <Loader2
                  className="mr-1.5 h-3.5 w-3.5 animate-spin"
                  aria-hidden="true"
                />
              ) : (
                <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              )}
              批量删除
              {validSelectedIds.length > 0
                ? `（${validSelectedIds.length}）`
                : ""}
            </Button>
          </div>
        </div>
      </section>

      {/* ── Results ──────────────────────────────────────────────────────── */}
      <p className="sr-only" role="status" aria-live="polite">
        {isLoading
          ? "正在加载项目"
          : isError
          ? "项目列表加载失败"
          : `共 ${projects.length} 个项目，当前显示 ${filteredProjects.length} 个`}
      </p>

      <div className="mt-6" aria-busy={isFetching}>
        {isLoading ? (
          <div
            role="status"
            aria-live="polite"
            className="grid gap-4 md:grid-cols-2"
          >
            {Array.from({ length: 4 }).map((_, i) => (
              <div
                key={i}
                className="rounded-md border border-border bg-card p-5"
              >
                <div className="flex items-center justify-between">
                  <div className="h-3 w-16 animate-pulse rounded-sm bg-muted" />
                  <div className="h-4 w-14 animate-pulse rounded-sm bg-muted" />
                </div>
                <div className="mt-6 h-2.5 w-14 animate-pulse rounded-sm bg-muted/70" />
                <div className="mt-3 h-6 w-3/4 animate-pulse rounded-sm bg-muted" />
                <div className="mt-3 space-y-2">
                  <div className="h-2.5 w-full animate-pulse rounded-sm bg-muted/60" />
                  <div className="h-2.5 w-4/5 animate-pulse rounded-sm bg-muted/60" />
                </div>
                <div className="mt-6 flex items-center justify-between border-t border-border pt-3.5">
                  <div className="h-2.5 w-24 animate-pulse rounded-sm bg-muted/60" />
                  <div className="h-5 w-5 animate-pulse rounded-sm bg-muted/60" />
                </div>
              </div>
            ))}
            <span className="sr-only">正在加载项目…</span>
          </div>
        ) : isError ? (
          <div
            role="alert"
            className="overflow-hidden rounded-md border border-destructive/30 bg-card p-6 sm:p-8"
          >
            <div className="flex items-start gap-4">
              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-[3px] border border-destructive/30 bg-destructive/10 text-destructive">
                <AlertTriangle className="h-[18px] w-[18px]" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <h2 className="font-serif text-[22px] leading-tight tracking-[-0.01em]">
                  项目列表没有加载出来。
                </h2>
                <p className="mt-2 text-[13.5px] leading-[1.85] text-muted-foreground">
                  可能是后端暂时不可用，或者这次请求失败了。错误原因如下，你可以直接重试。
                </p>
                <p className="mt-3 break-words rounded-[3px] border border-border bg-background/60 px-3 py-2 font-mono text-[11px] leading-relaxed text-muted-foreground">
                  {errorMessage}
                </p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    void refetch();
                  }}
                  disabled={isFetching}
                  className="mt-4 h-9 rounded-md border-border bg-card px-3.5 text-[12.5px] shadow-none"
                >
                  <RefreshCw
                    className={cn(
                      "mr-1.5 h-3.5 w-3.5",
                      isFetching && "animate-spin"
                    )}
                    aria-hidden="true"
                  />
                  {isFetching ? "正在重试…" : "重新加载"}
                </Button>
              </div>
            </div>
          </div>
        ) : projects.length === 0 ? (
          <div className="relative overflow-hidden rounded-md border border-dashed border-border bg-card/60 px-6 py-14 text-center sm:py-16">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 bg-blueprint opacity-40 mask-fade-radial"
            />
            <div className="relative mx-auto flex max-w-md flex-col items-center">
              <span className="inline-flex h-12 w-12 items-center justify-center rounded-[3px] border border-border bg-card text-brand">
                <FolderPlus className="h-5 w-5" aria-hidden="true" />
              </span>
              <h2 className="mt-5 font-serif text-[26px] leading-tight tracking-[-0.015em]">
                还没有项目。
              </h2>
              <p className="mt-3 text-[13.5px] leading-[1.9] text-muted-foreground">
                新建第一个项目，放入手头的材料，再选择最接近的场景模板。推演的每一步都会留在记录里。
              </p>
              <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
                <Button
                  type="button"
                  onClick={openCreateDialog}
                  className="h-10 rounded-md px-4 text-[13px]"
                >
                  <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
                  新建第一个项目
                </Button>
                <Link
                  to="/scenarios"
                  className="inline-flex h-10 items-center gap-1.5 px-2 text-[13px] text-muted-foreground underline decoration-border underline-offset-4 transition-colors hover:text-foreground"
                >
                  先看看场景模板
                </Link>
              </div>
            </div>
          </div>
        ) : filteredProjects.length === 0 ? (
          <div className="rounded-md border border-dashed border-border bg-card/60 px-6 py-12 text-center sm:py-14">
            <span className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-[3px] border border-border bg-card text-muted-foreground">
              <SearchX className="h-5 w-5" aria-hidden="true" />
            </span>
            <h2 className="mt-5 font-serif text-[24px] leading-tight tracking-[-0.015em]">
              没有符合条件的项目。
            </h2>
            <p className="mx-auto mt-2 max-w-md text-[13px] leading-[1.85] text-muted-foreground">
              换个关键词，或者放宽场景与状态筛选。当前共 {projects.length}{" "}
              个项目。
            </p>
            <Button
              type="button"
              variant="outline"
              onClick={clearFilters}
              className="mt-5 h-9 rounded-md border-border bg-card px-4 text-[12.5px] shadow-none"
            >
              清除筛选
            </Button>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {filteredProjects.map((p) => {
              const isSelected = selectedSet.has(p.id);
              const typeLabel = resolveTypeLabel(p.scenario_type, scenarios);
              return (
                <article
                  key={p.id}
                  className={cn(
                    "group relative flex flex-col rounded-md border bg-card p-5 transition-colors duration-150",
                    isSelected
                      ? "border-brand/60 bg-brand-soft/40 shadow-[inset_0_0_0_1px_hsl(var(--brand)/0.35)]"
                      : "border-border hover:border-foreground/25"
                  )}
                >
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex min-w-0 items-center gap-2.5">
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={(e) =>
                          toggleSelectOne(p.id, e.target.checked)
                        }
                        aria-label={`选择项目 ${p.name}`}
                        title="加入批量删除"
                        className="relative z-10 h-4 w-4 shrink-0 cursor-pointer rounded border-border bg-background"
                      />
                      <span className="truncate font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                        {p.code || p.id.slice(0, 8)}
                      </span>
                    </div>
                    <span className="inline-flex min-w-0 max-w-[55%] items-center gap-1.5 rounded-[3px] border border-border bg-background/60 px-2 py-0.5 text-[10.5px] text-muted-foreground">
                      <span
                        aria-hidden="true"
                        className={cn(
                          "h-1.5 w-1.5 shrink-0 rounded-full",
                          isLiveStatus(p.status)
                            ? "bg-brand"
                            : "bg-muted-foreground/40"
                        )}
                      />
                      <span className="truncate">{statusLabel(p.status)}</span>
                    </span>
                  </div>

                  <p className="mt-5 font-mono text-[9.5px] uppercase tracking-[0.18em] text-brand">
                    {typeLabel}
                  </p>

                  <h2 className="mt-2 line-clamp-2 break-words font-serif text-[22px] font-semibold leading-[1.3] tracking-[-0.01em] text-foreground">
                    <Link
                      to={`/projects/${p.id}`}
                      className="rounded-sm after:absolute after:inset-0 after:rounded-md focus-visible:outline-none focus-visible:after:outline focus-visible:after:outline-2 focus-visible:after:outline-offset-2 focus-visible:after:outline-ring"
                    >
                      {p.name}
                    </Link>
                  </h2>

                  <p
                    className={cn(
                      "mt-2 line-clamp-2 min-h-[2.6em] pb-5 text-[13px] leading-[1.7]",
                      p.description
                        ? "text-muted-foreground"
                        : "text-muted-foreground/60"
                    )}
                  >
                    {p.description || "尚未填写项目描述。"}
                  </p>

                  <div className="mt-auto flex items-center justify-between gap-3 border-t border-border pt-3.5">
                    <span
                      className="truncate font-mono text-[10px] tracking-[0.04em] text-muted-foreground"
                      title={`创建于 ${formatDate(p.created_at)}`}
                    >
                      更新于 {formatDate(p.updated_at)}
                    </span>
                    <div className="relative z-10 flex shrink-0 items-center gap-1.5">
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label={`删除项目 ${p.name}`}
                        title={`删除项目 ${p.name}`}
                        onClick={(e) => {
                          void handleDelete(e, p.id);
                        }}
                        className="h-8 w-8 rounded-[3px] text-muted-foreground shadow-none hover:bg-destructive/10 hover:text-destructive"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                      <span
                        aria-hidden="true"
                        className="inline-flex h-8 w-8 items-center justify-center rounded-[3px] border border-border bg-background/60 text-muted-foreground transition-colors group-hover:border-brand/40 group-hover:text-brand"
                      >
                        <ArrowUpRight
                          className="h-3.5 w-3.5"
                          aria-hidden="true"
                        />
                      </span>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>

      {/* ── Create project dialog ───────────────────────────────────────── */}
      <Dialog open={open} onOpenChange={handleOpenChange}>
        <DialogContent className="max-w-[480px] gap-0 overflow-hidden rounded-lg border-border bg-card p-0 shadow-instrument sm:rounded-lg">
          <div className="border-b border-border bg-background/40 px-6 pb-5 pt-6">
            <p className="editorial-kicker">New project</p>
            <DialogHeader className="mt-2 space-y-0 text-left">
              <DialogTitle className="pr-6 font-serif text-[24px] font-semibold leading-tight tracking-[-0.015em]">
                创建新项目
              </DialogTitle>
              <DialogDescription className="mt-2 text-[13px] leading-relaxed text-muted-foreground">
                先给项目起个名字，再选择最接近的场景模板。创建后可以继续补充材料、角色与规则。
              </DialogDescription>
            </DialogHeader>
          </div>

          <form onSubmit={handleCreate} className="px-6 py-5" noValidate>
            <div className="space-y-5">
              <div className="space-y-2">
                <label
                  htmlFor="project-name"
                  className="flex items-baseline gap-1.5 text-[12.5px] font-medium text-foreground"
                >
                  项目名称
                  <span aria-hidden="true" className="text-brand">
                    *
                  </span>
                </label>
                <Input
                  id="project-name"
                  ref={nameInputRef}
                  placeholder="例如：华东区舆情回应演练"
                  value={form.name}
                  maxLength={255}
                  autoComplete="off"
                  aria-required="true"
                  onChange={(e) => {
                    setForm({ ...form, name: e.target.value });
                    if (createError) setCreateError(null);
                  }}
                  className="h-10 rounded-md border-border bg-background text-[13.5px] shadow-none"
                />
              </div>

              <div className="space-y-2">
                <label
                  htmlFor="project-scenario"
                  className="block text-[12.5px] font-medium text-foreground"
                >
                  场景模板
                  <span aria-hidden="true" className="ml-1 text-brand">
                    *
                  </span>
                </label>
                <Select
                  value={form.scenario_type}
                  onValueChange={(value) =>
                    setForm((prev) => ({ ...prev, scenario_type: value }))
                  }
                >
                  <SelectTrigger
                    id="project-scenario"
                    aria-label="场景模板"
                    className="h-10 rounded-md border-border bg-background text-[13.5px] shadow-none"
                  >
                    <SelectValue placeholder="选择场景模板" />
                  </SelectTrigger>
                  <SelectContent>
                    {scenarioOptions.map((t) => (
                      <SelectItem key={t.value} value={t.value}>
                        {t.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {!scenarioOptions.length ? (
                  <p
                    role="status"
                    className="rounded-[3px] border border-destructive/30 bg-destructive/5 px-3 py-2 text-xs leading-relaxed text-destructive"
                  >
                    暂无可用场景，请先在“场景管理”中启用至少一个场景。
                  </p>
                ) : null}
              </div>

              <div className="space-y-2">
                <label
                  htmlFor="project-description"
                  className="flex items-baseline justify-between text-[12.5px] font-medium text-foreground"
                >
                  <span>项目描述</span>
                  <span className="text-[11px] font-normal text-muted-foreground">
                    可选
                  </span>
                </label>
                <Textarea
                  id="project-description"
                  placeholder="这次推演想回答什么问题？手头有哪些材料？"
                  value={form.description}
                  onChange={(e) =>
                    setForm({ ...form, description: e.target.value })
                  }
                  rows={3}
                  className="min-h-[84px] resize-y rounded-md border-border bg-background text-[13.5px] shadow-none"
                />
              </div>

              {createError && (
                <p
                  role="alert"
                  className="rounded-[3px] border border-destructive/30 bg-destructive/5 px-3 py-2 text-[12.5px] leading-relaxed text-destructive"
                >
                  {createError}
                </p>
              )}
            </div>

            <div className="mt-6 flex flex-col-reverse gap-2 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-end">
              <Button
                type="button"
                variant="ghost"
                onClick={() => handleOpenChange(false)}
                disabled={creating}
                className="h-10 rounded-md px-4 text-[13px] text-muted-foreground"
              >
                取消
              </Button>
              <Button
                type="submit"
                disabled={
                  !form.name.trim() || !form.scenario_type || creating
                }
                className="h-10 rounded-md px-5 text-[13px]"
              >
                {creating && (
                  <Loader2
                    className="mr-1.5 h-4 w-4 animate-spin"
                    aria-hidden="true"
                  />
                )}
                {creating ? "正在创建…" : "创建项目"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
