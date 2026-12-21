import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  Check,
  ClipboardList,
  Cpu,
  Database,
  Factory,
  FileText,
  GitBranch,
  Layers,
  ListChecks,
  Moon,
  Network,
  ScrollText,
  Search,
  Sun,
  Workflow,
} from "lucide-react";
import { useTheme } from "@/components/theme/ThemeProvider";
import { BrandLockup } from "@/components/brand/BrandMark";
import { DecisionInstrument } from "@/components/brand/DecisionInstrument";
import { api } from "@/lib/api";
import { scenarioBlurb } from "@/lib/scenario-blurbs";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

const SECTION_LINKS = [
  { href: "#workflow", label: "推演流程" },
  { href: "#capabilities", label: "工作台能力" },
  { href: "#scenarios", label: "场景库" },
  { href: "#principles", label: "交付标准" },
];

const PROMISES = ["规则推演", "方案比较", "证据回看", "行动复盘"];

const VALUES: { icon: ReactNode; title: string; desc: string }[] = [
  {
    icon: <GitBranch className="h-4 w-4" aria-hidden="true" />,
    title: "规则推演",
    desc: "把缺口、约束与补供路径写进同一张链路图，逐节点算出可交付与未满足量。",
  },
  {
    icon: <BarChart3 className="h-4 w-4" aria-hidden="true" />,
    title: "方案比较",
    desc: "同一输入快照下并排比较可交付数量、缺口与增量费用，推荐方案给出依据。",
  },
  {
    icon: <Search className="h-4 w-4" aria-hidden="true" />,
    title: "证据回看",
    desc: "每个结论都能回到来源材料、实体关系、规则记录与引用片段。",
  },
  {
    icon: <ListChecks className="h-4 w-4" aria-hidden="true" />,
    title: "行动复盘",
    desc: "推演结论沉淀为报告与行动项，回看假设、选择与后续变化。",
  },
];

const WORKFLOW = [
  {
    step: "01",
    icon: <ClipboardList className="h-4 w-4" aria-hidden="true" />,
    title: "建项目，选定场景",
    desc: "从行业场景模板起步，确定交付目标、数据口径与需要回答的问题。",
    tags: "项目 · 场景模板",
  },
  {
    step: "02",
    icon: <Database className="h-4 w-4" aria-hidden="true" />,
    title: "材料入池，提取图谱",
    desc: "上传交付计划、产能与物料记录，提取实体与关系，形成可查证的资料底座。",
    tags: "文档 · 实体关系",
  },
  {
    step: "03",
    icon: <GitBranch className="h-4 w-4" aria-hidden="true" />,
    title: "规则推演，方案比较",
    desc: "沿交付链路逐个节点核算，比较不同干预方案的可交付、缺口与增量费用。",
    tags: "规则引擎 · 方案对比",
  },
  {
    step: "04",
    icon: <ListChecks className="h-4 w-4" aria-hidden="true" />,
    title: "报告沉淀，行动复盘",
    desc: "输出报告中心可查的报告与证据链，把选择理由与后续行动一起留档。",
    tags: "报告 · 图谱 · 复盘",
  },
];

const CAPABILITIES: {
  icon: ReactNode;
  title: string;
  desc: string;
  to: string;
  cta: string;
  tag: string;
}[] = [
  {
    icon: <Workflow className="h-5 w-5" aria-hidden="true" />,
    title: "交付链路推演",
    desc: "在设计评审风格的深蓝画布上查看节点库存、可交付量、缺口与约束建议。",
    to: "/industry",
    cta: "打开工业推演",
    tag: "Industry",
  },
  {
    icon: <Network className="h-5 w-5" aria-hidden="true" />,
    title: "图谱洞察",
    desc: "横向查看各项目的实体规模、关系密度与主要实体类型，一键进入项目图谱。",
    to: "/graph",
    cta: "查看图谱洞察",
    tag: "Graph",
  },
  {
    icon: <FileText className="h-5 w-5" aria-hidden="true" />,
    title: "报告中心",
    desc: "汇总各项目的推演报告：类型、状态、更新时间一目了然，支持在线查看与导出。",
    to: "/reports",
    cta: "进入报告中心",
    tag: "Reports",
  },
  {
    icon: <Layers className="h-5 w-5" aria-hidden="true" />,
    title: "场景库",
    desc: "管理行业场景模板：推演阶段、参与角色与规则配置集中维护，随取随用。",
    to: "/scenarios",
    cta: "浏览场景库",
    tag: "Scenarios",
  },
  {
    icon: <Cpu className="h-5 w-5" aria-hidden="true" />,
    title: "模型路由",
    desc: "为不同任务分配推理模型，查看调用记录与用量，保障每次推演稳定执行。",
    to: "/llm",
    cta: "配置模型路由",
    tag: "Routing",
  },
  {
    icon: <ScrollText className="h-5 w-5" aria-hidden="true" />,
    title: "运行日志",
    desc: "按项目回看每次推演的执行步骤、状态与耗时，定位过程、留存运行记录。",
    to: "/logs",
    cta: "查看运行日志",
    tag: "Logs",
  },
];

const PRINCIPLES = [
  {
    title: "证据链可回看",
    desc: "结论、规则与来源材料逐条对应，点开任意数字都能看到它从哪里来。",
  },
  {
    title: "约束状态可识别",
    desc: "未满足项同时带有图标、文字与警示色，不只依赖颜色传达信息。",
  },
  {
    title: "方案可比较",
    desc: "同一输入快照下比较可交付、缺口与费用，再给出推荐与理由。",
  },
  {
    title: "行动可复盘",
    desc: "推演记录沉淀为项目资产，报告与行动项支持回看、导出和后续跟踪。",
  },
];

function SectionHeader({
  kicker,
  title,
  desc,
  children,
}: {
  kicker: string;
  title: ReactNode;
  desc?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
      <div className="min-w-0 max-w-2xl">
        <p className="bp-kicker flex items-center gap-2">
          <span className="h-px w-5 bg-primary" aria-hidden="true" />
          {kicker}
        </p>
        <h2 className="mt-2 text-[24px] font-semibold leading-tight tracking-[-0.01em] sm:text-[28px]">{title}</h2>
        {desc && <p className="mt-2.5 text-[14px] leading-relaxed text-muted-foreground">{desc}</p>}
      </div>
      {children}
    </div>
  );
}

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const themeLabel = theme === "dark" ? "切换为日间模式" : "切换为夜间模式";
  const year = new Date().getFullYear();

  const scenariosQuery = useQuery({
    queryKey: ["scenarios"],
    queryFn: () => api.listScenarios(),
    staleTime: 60_000,
  });
  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: () => api.listProjects(),
    staleTime: 60_000,
  });

  const scenarios = scenariosQuery.data ?? [];
  const showcase = scenarios.slice(0, 4);

  return (
    <div className="min-h-screen bg-background text-foreground">
      <a
        href="#landing-main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[80] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:text-primary-foreground"
      >
        跳到主要内容
      </a>

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <header className="relative z-40 border-b border-border bg-card/90 backdrop-blur md:sticky md:top-0">
        <div className="mx-auto flex h-16 w-full max-w-[1320px] items-center gap-4 px-5 sm:px-8 lg:px-10">
          <Link to="/" aria-label="硅基沙盒首页" className="shrink-0 rounded-sm">
            <BrandLockup />
          </Link>

          <nav aria-label="页面导航" className="hidden flex-1 items-center justify-center gap-7 lg:flex">
            {SECTION_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="text-[13px] text-muted-foreground underline-offset-4 transition-colors hover:text-foreground hover:underline"
              >
                {link.label}
              </a>
            ))}
          </nav>

          <div className="ml-auto flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={themeLabel}
              title={themeLabel}
              className="relative inline-flex h-9 w-9 items-center justify-center rounded-md border border-border bg-card text-foreground transition-colors hover:bg-accent"
            >
              <Sun
                className={cn("h-4 w-4 transition-all", theme === "dark" && "rotate-90 scale-0")}
                aria-hidden="true"
              />
              <Moon
                className={cn(
                  "absolute h-4 w-4 transition-all",
                  theme === "light" ? "-rotate-90 scale-0" : "rotate-0 scale-100",
                )}
                aria-hidden="true"
              />
            </button>
            <Button asChild className="h-9 rounded-md px-3.5 text-[13px] sm:px-4">
              <Link to="/projects">
                进入工作台
                <ArrowRight className="ml-1.5 h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </div>
        </div>
      </header>

      <main id="landing-main">
        {/* ── Hero: light blueprint work surface + dark linkage canvas ─── */}
        <section className="relative overflow-hidden border-b border-border bg-blueprint">
          <div className="mx-auto grid w-full max-w-[1320px] items-center gap-10 px-5 pb-12 pt-10 sm:px-8 sm:pb-16 sm:pt-14 lg:grid-cols-[1.02fr_1.06fr] lg:gap-12 lg:px-10">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
                <span className="rounded-sm border border-primary/25 bg-brand-soft px-2 py-0.5 font-mono text-[10.5px] font-semibold uppercase tracking-[0.14em] text-primary">
                  HB-01
                </span>
                <span className="bp-kicker">工业决策推演工作台</span>
              </div>

              <h1 className="mt-4 text-[30px] font-semibold leading-[1.2] tracking-[-0.02em] sm:text-[32px] lg:text-[36px] lg:leading-[1.18]">
                把一次交付决策，
                <br className="hidden sm:block" />
                <span className="text-primary">推演成可回看的证据链。</span>
              </h1>

              <p className="mt-4 max-w-xl text-[15px] leading-relaxed text-muted-foreground sm:text-[16px]">
                硅基沙盒把材料、规则与方案放进同一张图纸：沿交付链路逐个节点核算，比较可交付、缺口与增量费用，
                留下可追溯的证据链与可复盘的行动记录。
              </p>

              <div className="mt-6 flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center">
                <Button asChild className="h-11 rounded-md px-5 text-[14px] shadow-instrument">
                  <Link to="/projects?new=1">
                    <span className="font-mono text-[11px] opacity-70" aria-hidden="true">
                      01
                    </span>
                    <span className="mx-1.5">开始一次推演</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
                <Button asChild variant="outline" className="h-11 rounded-md bg-card px-5 text-[14px]">
                  <Link to="/projects">
                    浏览项目总览
                    <ArrowUpRight className="ml-1.5 h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
              </div>

              <ul className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2" aria-label="工作台价值">
                {PROMISES.map((p) => (
                  <li key={p} className="flex items-center gap-1.5 text-[12.5px] font-medium text-foreground">
                    <span className="flex h-4 w-4 items-center justify-center rounded-full bg-brand-soft text-primary">
                      <Check className="h-2.5 w-2.5" aria-hidden="true" />
                    </span>
                    {p}
                  </li>
                ))}
              </ul>

              <dl className="mt-7 grid max-w-lg grid-cols-3 gap-px overflow-hidden rounded-lg border border-border bg-border">
                {[
                  { k: "推演阶段", v: "4", u: "步闭环" },
                  {
                    k: "场景模板",
                    v: projectsQuery.isSuccess || scenariosQuery.isSuccess ? String(scenarios.length) : "—",
                    u: "套可用",
                  },
                  { k: "决策资产", v: "3", u: "类可回溯" },
                ].map((s) => (
                  <div key={s.k} className="bg-card px-3.5 py-3">
                    <dt className="text-[11px] text-muted-foreground">{s.k}</dt>
                    <dd className="mt-1 flex items-baseline gap-1.5">
                      <span className="bp-num text-[22px] font-semibold leading-none">{s.v}</span>
                      <span className="text-[10.5px] text-muted-foreground">{s.u}</span>
                    </dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Dark blueprint canvas */}
            <div className="relative min-w-0">
              <div className="bp-canvas relative overflow-hidden rounded-xl p-2 shadow-blueprint sm:p-3">
                <div className="flex items-center justify-between gap-3 px-3 pb-3 pt-2">
                  <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.16em] text-canvas-foreground/55">
                    <span className="flex gap-1" aria-hidden="true">
                      <span className="h-1.5 w-1.5 rounded-full bg-primary" />
                      <span className="h-1.5 w-1.5 rounded-full bg-canvas-foreground/25" />
                      <span className="h-1.5 w-1.5 rounded-full bg-canvas-foreground/25" />
                    </span>
                    Blueprint · Linkage Map
                  </div>
                  <span className="rounded-sm border border-canvas-foreground/15 px-2 py-0.5 font-mono text-[10px] text-canvas-foreground/70">
                    方案 C · 推荐
                  </span>
                </div>
                <div className="rounded-lg border border-canvas-foreground/10 bg-canvas/40 p-4 sm:p-5">
                  <DecisionInstrument />
                </div>
              </div>
              <p className="mt-3 px-1 text-[11.5px] leading-relaxed text-muted-foreground">
                示例：车载显示模组缺料保交付 — 黄石 → 武汉 → 襄阳 / 十堰 的交付链路推演。
              </p>
            </div>
          </div>
        </section>

        {/* ── Value strip ──────────────────────────────────────────────── */}
        <section className="border-b border-border bg-card">
          <div className="mx-auto grid w-full max-w-[1320px] gap-px bg-border px-0 sm:grid-cols-2 lg:grid-cols-4">
            {VALUES.map((v) => (
              <div key={v.title} className="min-w-0 bg-card px-5 py-6 sm:px-7 lg:px-8">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-md bg-brand-soft text-primary">
                    {v.icon}
                  </span>
                  <h3 className="text-[15px] font-semibold">{v.title}</h3>
                </div>
                <p className="mt-3 text-[13px] leading-relaxed text-muted-foreground">{v.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* ── Workflow ─────────────────────────────────────────────────── */}
        <section id="workflow" className="scroll-mt-24 border-b border-border">
          <div className="mx-auto w-full max-w-[1320px] px-5 py-14 sm:px-8 sm:py-16 lg:px-10">
            <SectionHeader
              kicker="Workflow · 推演流程"
              title="从材料到行动，四步走完一次推演"
              desc="每一步都留下可复核的输出：项目设定、图谱实体、规则结论与报告记录，前后衔接成一条完整链路。"
            />
            <ol className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {WORKFLOW.map((w, i) => (
                <li key={w.step} className="bp-card relative flex min-w-0 flex-col p-5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="bp-num text-[26px] font-semibold leading-none text-primary/85">{w.step}</span>
                    <span className="flex h-8 w-8 items-center justify-center rounded-md border border-border bg-muted text-foreground">
                      {w.icon}
                    </span>
                  </div>
                  <div className="mt-4 flex items-center gap-2">
                    <h3 className="text-[16px] font-semibold leading-snug">{w.title}</h3>
                  </div>
                  <p className="mt-2 flex-1 text-[13px] leading-relaxed text-muted-foreground">{w.desc}</p>
                  <div className="mt-4 flex items-center gap-2 border-t border-border pt-3">
                    <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-muted-foreground">
                      {w.tags}
                    </span>
                    {i < WORKFLOW.length - 1 && (
                      <ArrowRight className="ml-auto h-3.5 w-3.5 text-primary/70" aria-hidden="true" />
                    )}
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* ── Capabilities ─────────────────────────────────────────────── */}
        <section id="capabilities" className="scroll-mt-24 border-b border-border bg-blueprint-fine">
          <div className="mx-auto w-full max-w-[1320px] px-5 py-14 sm:px-8 sm:py-16 lg:px-10">
            <SectionHeader
              kicker="Capabilities · 工作台能力"
              title="一张工作台，承载决策全流程"
              desc="从项目总览到工业推演、报告与图谱，每个入口都连到真实的数据与可执行的操作。"
            >
              <Button asChild variant="outline" className="h-9 rounded-md bg-card">
                <Link to="/projects">
                  查看全部入口
                  <ArrowUpRight className="ml-1.5 h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </Button>
            </SectionHeader>

            <div className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {CAPABILITIES.map((c) => (
                <Link
                  key={c.title}
                  to={c.to}
                  className="bp-card group flex min-w-0 flex-col p-5 transition-colors hover:border-primary/45 focus-visible:outline-offset-2"
                >
                  <div className="flex items-start justify-between gap-3">
                    <span className="flex h-10 w-10 items-center justify-center rounded-md bg-brand-soft text-primary">
                      {c.icon}
                    </span>
                    <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
                      {c.tag}
                    </span>
                  </div>
                  <h3 className="mt-4 text-[16.5px] font-semibold leading-snug">{c.title}</h3>
                  <p className="mt-2 flex-1 text-[13px] leading-relaxed text-muted-foreground">{c.desc}</p>
                  <span className="mt-4 inline-flex items-center gap-1 border-t border-border pt-3 text-[12.5px] font-medium text-primary">
                    {c.cta}
                    <ArrowRight
                      className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </span>
                </Link>
              ))}
            </div>
          </div>
        </section>

        {/* ── Scenarios from real API ──────────────────────────────────── */}
        <section id="scenarios" className="scroll-mt-24 border-b border-border">
          <div className="mx-auto w-full max-w-[1320px] px-5 py-14 sm:px-8 sm:py-16 lg:px-10">
            <SectionHeader
              kicker="Scenarios · 场景库"
              title="从场景模板起步，把行业约束带进推演"
              desc="场景模板定义了推演阶段、参与角色与规则配置；选定一个模板，就能开始一次结构清晰的推演。"
            >
              <div className="flex flex-wrap gap-2">
                <Button asChild variant="outline" className="h-9 rounded-md bg-card">
                  <Link to="/scenarios">
                    <Layers className="mr-1.5 h-4 w-4" aria-hidden="true" />
                    场景库
                  </Link>
                </Button>
                <Button asChild className="h-9 rounded-md">
                  <Link to="/industry">
                    <Factory className="mr-1.5 h-4 w-4" aria-hidden="true" />
                    工业推演
                  </Link>
                </Button>
              </div>
            </SectionHeader>

            {scenariosQuery.isLoading ? (
              <div className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4" role="status" aria-live="polite">
                <span className="sr-only">正在读取场景模板…</span>
                {Array.from({ length: 4 }).map((_, i) => (
                  <div key={i} className="bp-card p-5" aria-hidden="true">
                    <div className="h-2.5 w-16 animate-pulse rounded-sm bg-muted" />
                    <div className="mt-3 h-5 w-2/3 animate-pulse rounded-sm bg-muted" />
                    <div className="mt-4 h-2.5 w-full animate-pulse rounded-sm bg-muted/70" />
                    <div className="mt-2 h-2.5 w-4/5 animate-pulse rounded-sm bg-muted/70" />
                  </div>
                ))}
              </div>
            ) : showcase.length === 0 ? (
              <div className="bp-card mt-8 flex flex-wrap items-center justify-between gap-4 p-6">
                <div className="min-w-0">
                  <h3 className="text-[15px] font-semibold">从模板库挑选适合你业务的推演起点</h3>
                  <p className="mt-1 text-[13px] text-muted-foreground">
                    在场景库中查看可用模板，配置推演阶段与规则，或直接开始工业交付推演。
                  </p>
                </div>
                <Button asChild className="h-9 rounded-md">
                  <Link to="/scenarios">
                    前往场景库
                    <ArrowRight className="ml-1.5 h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </Button>
              </div>
            ) : (
              <div className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {showcase.map((sc) => (
                  <Link
                    key={sc.id}
                    to="/scenarios"
                    className="bp-card group flex min-w-0 flex-col p-5 transition-colors hover:border-primary/45 focus-visible:outline-offset-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate font-mono text-[10px] uppercase tracking-[0.12em] text-primary">
                        {sc.scenario_type}
                      </span>
                      <span
                        className={cn(
                          "shrink-0 rounded-sm border px-1.5 py-0.5 text-[10.5px]",
                          sc.enabled
                            ? "border-primary/25 bg-brand-soft text-primary"
                            : "border-border bg-muted text-muted-foreground",
                        )}
                      >
                        {sc.enabled ? "已启用" : "已停用"}
                      </span>
                    </div>
                    <h3 className="mt-3 line-clamp-2 text-[16px] font-semibold leading-snug">{sc.display_name}</h3>
                    <p className="mt-2 line-clamp-3 flex-1 text-[12.5px] leading-relaxed text-muted-foreground">
                      {scenarioBlurb(sc.scenario_type, sc.description)}
                    </p>
                    <div className="mt-4 flex items-center justify-between gap-2 border-t border-border pt-3">
                      <span className="font-mono text-[10.5px] text-muted-foreground">v{sc.version_no}</span>
                      <span className="inline-flex items-center gap-1 text-[12px] font-medium text-primary">
                        查看模板
                        <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* ── Principles: dark blueprint band ──────────────────────────── */}
        <section id="principles" className="scroll-mt-24 border-b border-border">
          <div className="mx-auto w-full max-w-[1320px] px-5 py-14 sm:px-8 sm:py-16 lg:px-10">
            <div className="bg-blueprint-dark relative overflow-hidden rounded-xl border border-canvas px-5 py-8 shadow-blueprint sm:px-9 sm:py-10">
              <div className="grid gap-8 lg:grid-cols-[0.85fr_1.15fr] lg:gap-12">
                <div className="min-w-0">
                  <p className="flex items-center gap-2 font-mono text-[11px] font-semibold uppercase tracking-[0.16em] text-canvas-foreground/60">
                    <span className="h-px w-5 bg-primary" aria-hidden="true" />
                    Standards · 交付标准
                  </p>
                  <h2 className="mt-3 text-[24px] font-semibold leading-tight tracking-[-0.01em] text-canvas-foreground sm:text-[28px]">
                    一套可以复盘的标准
                  </h2>
                  <p className="mt-3 max-w-md text-[14px] leading-relaxed text-canvas-foreground/70">
                    数字有来处，结论有依据，选择有记录。每一次推演都按同一套标准沉淀为可查阅的决策资产。
                  </p>
                  <Button asChild className="mt-6 h-10 rounded-md px-4">
                    <Link to="/projects">
                      进入工作台
                      <ArrowRight className="ml-1.5 h-4 w-4" aria-hidden="true" />
                    </Link>
                  </Button>
                </div>
                <ol className="grid gap-px overflow-hidden rounded-lg border border-canvas-foreground/12 bg-canvas-foreground/12 sm:grid-cols-2">
                  {PRINCIPLES.map((p, i) => (
                    <li key={p.title} className="bg-canvas px-5 py-5">
                      <div className="flex items-center gap-2">
                        <span className="bp-num text-[11px] font-semibold text-primary">
                          {String(i + 1).padStart(2, "0")}
                        </span>
                        <h3 className="text-[15px] font-semibold text-canvas-foreground">{p.title}</h3>
                      </div>
                      <p className="mt-2 text-[12.5px] leading-relaxed text-canvas-foreground/65">{p.desc}</p>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          </div>
        </section>

        {/* ── Closing CTA ──────────────────────────────────────────────── */}
        <section className="border-b border-border bg-blueprint">
          <div className="mx-auto flex w-full max-w-[1320px] flex-wrap items-center justify-between gap-6 px-5 py-12 sm:px-8 lg:px-10">
            <div className="min-w-0 max-w-2xl">
              <p className="bp-kicker">Start here</p>
              <h2 className="mt-2 text-[24px] font-semibold leading-tight tracking-[-0.01em] sm:text-[28px]">
                把下一次决策，搬上工作台。
              </h2>
              <p className="mt-2 text-[14px] leading-relaxed text-muted-foreground">
                新建项目，选定场景，把材料、规则与方案放进同一条可回看的链路。
              </p>
            </div>
            <div className="flex flex-wrap gap-2.5">
              <Button asChild className="h-11 rounded-md px-5 text-[14px]">
                <Link to="/projects?new=1">
                  新建推演项目
                  <ArrowRight className="ml-1.5 h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
              <Button asChild variant="outline" className="h-11 rounded-md bg-card px-5 text-[14px]">
                <Link to="/scenarios">先看场景库</Link>
              </Button>
            </div>
          </div>
        </section>
      </main>

      {/* ── Footer ─────────────────────────────────────────────────────── */}
      <footer className="bg-card">
        <div className="mx-auto w-full max-w-[1320px] px-5 py-10 sm:px-8 lg:px-10">
          <div className="flex flex-wrap items-start justify-between gap-8">
            <div className="min-w-0 max-w-sm">
              <Link to="/" aria-label="硅基沙盒首页" className="inline-block rounded-sm">
                <BrandLockup />
              </Link>
              <p className="mt-3 text-[12.5px] leading-relaxed text-muted-foreground">
                规则推演 · 证据回看 · 行动复盘。把工业交付决策过程中的材料、比较与结论，沉淀为可追溯的决策资产。
              </p>
            </div>
            <nav aria-label="页脚导航" className="grid grid-cols-2 gap-x-10 gap-y-2 text-[13px] sm:grid-cols-3">
              {[
                { to: "/projects", label: "项目总览" },
                { to: "/industry", label: "工业推演" },
                { to: "/scenarios", label: "场景库" },
                { to: "/reports", label: "报告中心" },
                { to: "/graph", label: "图谱洞察" },
                { to: "/llm", label: "模型路由" },
                { to: "/logs", label: "运行日志" },
              ].map((l) => (
                <Link key={l.to} to={l.to} className="text-muted-foreground transition-colors hover:text-primary">
                  {l.label}
                </Link>
              ))}
            </nav>
          </div>
          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-5">
            <p className="text-[11.5px] text-muted-foreground">
              © {year} 硅基沙盒 SiliconBox · 工业决策推演工作台
            </p>
            <a
              href="#"
              className="inline-flex items-center gap-1 text-[11.5px] text-muted-foreground transition-colors hover:text-primary"
            >
              回到顶部
              <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
