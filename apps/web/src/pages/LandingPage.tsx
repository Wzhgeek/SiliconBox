import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  FileCheck2,
  FilePlus2,
  GitBranch,
  Moon,
  Network,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  Users,
  type LucideIcon,
} from "lucide-react";
import { useTheme } from "@/components/theme/ThemeProvider";
import { BrandLockup } from "@/components/brand/BrandMark";
import { DecisionInstrument } from "@/components/brand/DecisionInstrument";
import { cn } from "@/lib/utils";

const SECTION_LINKS = [
  { href: "#workflow", label: "工作流" },
  { href: "#capabilities", label: "能力" },
  { href: "#use-cases", label: "应用场景" },
  { href: "#boundary", label: "边界" },
];

const PRINCIPLES = [
  {
    title: "证据先于观点",
    detail: "原始记录、模型推断与缺口分开呈现，不混在一段流畅的叙述里。",
  },
  {
    title: "不伪造确定性",
    detail: "分支只是情境中的模型估计，不写成胜率，也不写成预言。",
  },
  {
    title: "失败可见",
    detail: "缺失、过期与未验证状态直接说出来，而不是被留白盖过去。",
  },
];

const WORKFLOW: {
  title: string;
  detail: string;
  output: string;
  icon: LucideIcon;
}[] = [
  {
    title: "放入材料",
    detail: "导入事件时间线、角色档案与背景资料，把材料输入与推演设定分开。",
    output: "证据与图谱",
    icon: FilePlus2,
  },
  {
    title: "设定情境",
    detail: "选择场景模板，定义角色、互动规则与推演轮次，把讨论限定在明确的假设之内。",
    output: "场景与规则",
    icon: SlidersHorizontal,
  },
  {
    title: "运行推演",
    detail: "让多个角色在多轮互动中给出反应，并把不同选择展开成可比较的分支。",
    output: "分支与互动记录",
    icon: GitBranch,
  },
  {
    title: "回看记录",
    detail: "打开报告与可信页，查看引用映射、记录缺口与未能定位的来源。",
    output: "带引用的报告 / 可信记录",
    icon: FileCheck2,
  },
];

const CAPABILITIES: {
  title: string;
  detail: string;
  icon: LucideIcon;
}[] = [
  {
    title: "证据与图谱",
    detail:
      "时间线、角色与关系被整理成可检索的图谱，帮助发现线索之间的关联，而不是把结论悬在空中。",
    icon: Network,
  },
  {
    title: "角色与规则",
    detail:
      "为不同角色设定立场、约束与表达方式，让互动围绕明确规则发生，而不是泛泛的对话。",
    icon: Users,
  },
  {
    title: "分支与推演",
    detail:
      "把不同选择放进同一情境比较。分支由模型生成，只代表情境中的可能反应，不代表结果预测。",
    icon: GitBranch,
  },
  {
    title: "报告与核对",
    detail:
      "报告保留引用索引；可信页集中呈现引用映射与未能定位的缺口，帮助分辨哪些记录可核对、哪些仍缺失。",
    icon: FileCheck2,
  },
];

const USE_CASES = [
  {
    tag: "模板 · 舆情推演",
    title: "危机沟通",
    intro: "当一条消息开始失控，先推演回应顺序，再决定说什么。",
    points: [
      "把回应时间、渠道与措辞放进同一情境比较",
      "查看不同回应下，讨论焦点可能如何转移",
      "回到时间线与原始发言，核对推演依据",
    ],
    linkLabel: "用舆情推演模板开始",
  },
  {
    tag: "模板 · 案件推理",
    title: "谈判与教学",
    intro: "把一次谈判或一个案例，拆成可复盘的互动过程。",
    points: [
      "让不同角色在设定规则下多轮交锋",
      "在分支里比较让步、坚持与提问的后果",
      "用带引用的报告组织课堂讨论与复盘",
    ],
    linkLabel: "从案件推理模板开始",
  },
  {
    tag: "从已启用的场景出发",
    title: "战略规划",
    intro: "在投入资源之前，先把几种路径放到桌面上比较。",
    points: [
      "选择最接近你问题的已启用场景",
      "为关键不确定因素建立可对照的分支",
      "把证据缺口写进报告，作为下一步调研清单",
    ],
    linkLabel: "查看可用场景",
  },
];

const BOUNDARIES = [
  {
    title: "不预测结果",
    detail:
      "推演给出的是情境中的可能反应，不是胜率、概率承诺或对未来的断言。",
  },
  {
    title: "不把模型输出当作事实",
    detail:
      "未附事件引用的内容会被明确标为模型估计，读报告的人可以据此判断该信多少。",
  },
  {
    title: "不隐藏缺口",
    detail:
      "材料缺失、引用无法定位、推演未完成——这些状态会直接显示，而不是被一句流畅的话盖过去。",
  },
  {
    title: "不替你决定",
    detail:
      "工具不给出「应该怎么做」的指令，只把各条路径的依据与代价摆在一起。",
  },
];

function SectionHeading({
  index,
  kicker,
  title,
  children,
}: {
  index: string;
  kicker: string;
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="grid gap-5 md:grid-cols-12 md:gap-8">
      <div className="md:col-span-4">
        <p className="editorial-kicker flex items-center gap-2.5">
          <span className="text-brand">{index}</span>
          <span aria-hidden="true" className="h-px w-5 bg-border" />
          {kicker}
        </p>
        <h2 className="mt-4 font-serif text-[30px] leading-[1.2] tracking-[-0.015em] sm:text-[36px]">
          {title}
        </h2>
      </div>
      {children && (
        <div className="md:col-span-8 md:pt-8">
          <p className="max-w-2xl text-[15px] leading-[1.9] text-muted-foreground">
            {children}
          </p>
        </div>
      )}
    </div>
  );
}

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const themeLabel = theme === "dark" ? "切换为日间模式" : "切换为夜间模式";
  const year = new Date().getFullYear();

  return (
    <div className="min-h-screen bg-background text-foreground">
      <a
        href="#landing-main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[80] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:text-primary-foreground"
      >
        跳到主要内容
      </a>

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <header className="relative z-40 border-b border-border bg-background md:sticky md:top-0">
        <div className="mx-auto flex h-16 w-full max-w-[1320px] items-center gap-4 px-5 sm:px-8 lg:px-10">
          <Link
            to="/"
            aria-label="SiliconBox 首页"
            className="shrink-0 rounded-sm focus-visible:outline-offset-4"
          >
            <BrandLockup />
          </Link>

          <nav
            aria-label="页面导航"
            className="hidden flex-1 items-center justify-center gap-7 md:flex"
          >
            {SECTION_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="text-[13px] text-muted-foreground transition-colors hover:text-foreground"
              >
                {link.label}
              </a>
            ))}
          </nav>

          <div className="ml-auto flex shrink-0 items-center gap-2 md:ml-0">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={themeLabel}
              title={themeLabel}
              className="relative inline-flex h-9 w-9 items-center justify-center rounded-md border border-border bg-card text-foreground transition-colors hover:bg-accent"
            >
              <Sun
                className={cn(
                  "h-4 w-4 transition-all",
                  theme === "dark" && "rotate-90 scale-0"
                )}
                aria-hidden="true"
              />
              <Moon
                className={cn(
                  "absolute h-4 w-4 transition-all",
                  theme === "light"
                    ? "-rotate-90 scale-0"
                    : "rotate-0 scale-100"
                )}
                aria-hidden="true"
              />
            </button>
            <Link
              to="/projects"
              className="inline-flex h-9 items-center gap-1.5 rounded-md bg-primary px-3.5 text-[13px] font-medium text-primary-foreground transition-colors hover:bg-primary/90"
            >
              打开工作台
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>

        <nav
          aria-label="页面导航（移动端）"
          className="border-t border-border/70 md:hidden"
        >
          <div className="mx-auto flex max-w-[1320px] items-center gap-6 overflow-x-auto px-5 py-2.5 sm:px-8">
            {SECTION_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="whitespace-nowrap text-[12.5px] text-muted-foreground transition-colors hover:text-foreground"
              >
                {link.label}
              </a>
            ))}
          </div>
        </nav>
      </header>

      <main id="landing-main">
        {/* ── Hero ─────────────────────────────────────────────────────── */}
        <section className="hero-wash grain-overlay relative overflow-hidden border-b border-border">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-blueprint opacity-70 mask-fade-radial"
          />
          <div className="relative mx-auto w-full max-w-[1320px] px-5 pb-16 pt-14 sm:px-8 sm:pb-20 sm:pt-20 lg:px-10 lg:pb-24 lg:pt-24">
            <div className="grid items-center gap-14 lg:grid-cols-12 lg:gap-10 xl:gap-14">
              <div className="lg:col-span-6">
                <p className="editorial-kicker flex items-center gap-2.5">
                  <span aria-hidden="true" className="h-px w-6 bg-brand" />
                  SiliconBox · 情景推演工作台
                </p>

                <h1 className="mt-6 font-serif text-[42px] font-semibold leading-[1.14] tracking-[-0.025em] sm:text-[56px] lg:text-[58px] xl:text-[64px]">
                  不是预测未来，
                  <br />
                  <span className="text-brand">是推演选择。</span>
                </h1>

                <p className="mt-6 max-w-[34rem] text-[15.5px] leading-[1.95] text-muted-foreground sm:text-[16.5px]">
                  把材料、角色与多轮互动，组织成一条可回看的推演记录。在危机沟通、谈判教学与战略规划的讨论里，先比较不同选择，再核对留下的依据与缺口。
                </p>

                <div className="mt-8 flex flex-wrap items-center gap-3">
                  <Link
                    to="/projects"
                    className="group inline-flex h-12 items-center gap-2.5 rounded-md bg-primary px-5 text-[14px] font-medium text-primary-foreground transition-colors hover:bg-primary/90"
                  >
                    进入项目工作台
                    <ArrowRight
                      className="h-4 w-4 transition-transform group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </Link>
                  <a
                    href="#workflow"
                    className="inline-flex h-12 items-center gap-2 rounded-md border border-border bg-card/70 px-5 text-[14px] text-foreground transition-colors hover:border-foreground/25 hover:bg-card"
                  >
                    看看推演如何发生
                    <ArrowDown
                      className="h-4 w-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                  </a>
                </div>

                <ul className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-[12.5px] text-muted-foreground">
                  {["引用映射", "缺口直说", "分支标注为模型估计"].map(
                    (item) => (
                      <li key={item} className="flex items-center gap-2">
                        <span
                          aria-hidden="true"
                          className="h-1.5 w-1.5 shrink-0 bg-brand"
                        />
                        {item}
                      </li>
                    )
                  )}
                </ul>
              </div>

              <div className="lg:col-span-6">
                <DecisionInstrument className="animate-rise lg:ml-auto lg:mr-0" />
              </div>
            </div>
          </div>
        </section>

        {/* ── Principles band ──────────────────────────────────────────── */}
        <section
          aria-label="设计原则"
          className="border-b border-border bg-card/60"
        >
          <div className="mx-auto grid w-full max-w-[1320px] divide-y divide-border px-5 sm:px-8 md:grid-cols-3 md:divide-x md:divide-y-0 lg:px-10">
            {PRINCIPLES.map((principle, i) => (
              <div
                key={principle.title}
                className={cn(
                  "py-7 md:px-7",
                  i === 0 && "md:pl-0",
                  i === 2 && "md:pr-0"
                )}
              >
                <p className="font-mono text-[10px] tracking-[0.2em] text-brand">
                  {String(i + 1).padStart(2, "0")}
                </p>
                <p className="mt-2 text-[14px] font-medium text-foreground">
                  {principle.title}
                </p>
                <p className="mt-1 text-[12.5px] leading-relaxed text-muted-foreground">
                  {principle.detail}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* ── 01 Workflow ──────────────────────────────────────────────── */}
        <section id="workflow" className="scroll-mt-24 border-b border-border">
          <div className="mx-auto w-full max-w-[1320px] px-5 py-16 sm:px-8 sm:py-20 lg:px-10 lg:py-24">
            <SectionHeading
              index="01"
              kicker="Workflow"
              title="从一份材料，到一份能回看的报告。"
            >
              每一步都留下记录。哪些来自材料，哪些是模型的情境推演，哪些还缺证据——在同一个推演记录里对照。
            </SectionHeading>

            <ol className="mt-12 grid gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-2 lg:grid-cols-4">
              {WORKFLOW.map((step, i) => {
                const Icon = step.icon;
                return (
                  <li
                    key={step.title}
                    className="flex min-h-[236px] flex-col bg-card p-6 transition-colors hover:bg-background/60"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-[10px] tracking-[0.22em] text-muted-foreground">
                        STEP {String(i + 1).padStart(2, "0")}
                      </span>
                      <Icon className="h-4 w-4 text-brand" aria-hidden="true" />
                    </div>
                    <h3 className="mt-5 font-serif text-[22px] leading-tight tracking-[-0.01em]">
                      {step.title}
                    </h3>
                    <p className="mt-2.5 text-[13px] leading-[1.85] text-muted-foreground">
                      {step.detail}
                    </p>
                    <p className="mt-auto pt-5 font-mono text-[9.5px] uppercase tracking-[0.12em] text-muted-foreground/80">
                      <span aria-hidden="true" className="mr-1.5 text-brand">
                        →
                      </span>
                      产出 · {step.output}
                    </p>
                  </li>
                );
              })}
            </ol>
          </div>
        </section>

        {/* ── 02 Capabilities ──────────────────────────────────────────── */}
        <section
          id="capabilities"
          className="scroll-mt-24 border-b border-border bg-card/40"
        >
          <div className="mx-auto w-full max-w-[1320px] px-5 py-16 sm:px-8 sm:py-20 lg:px-10 lg:py-24">
            <SectionHeading
              index="02"
              kicker="Capabilities"
              title="四个部件，围绕同一份依据工作。"
            >
              不是又一个聊天窗口。SiliconBox 把材料、角色、分支与报告放在同一条记录里，让它们彼此对得上。
            </SectionHeading>

            <div className="mt-12 grid gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-2">
              {CAPABILITIES.map((capability, i) => {
                const Icon = capability.icon;
                return (
                  <article
                    key={capability.title}
                    className="bg-card p-6 sm:p-8"
                  >
                    <div className="flex items-center gap-3">
                      <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-[3px] border border-border bg-background/70 text-brand">
                        <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
                      </span>
                      <span className="font-mono text-[10px] tracking-[0.2em] text-muted-foreground">
                        {String(i + 1).padStart(2, "0")} / 04
                      </span>
                    </div>
                    <h3 className="mt-5 font-serif text-[23px] leading-tight tracking-[-0.01em]">
                      {capability.title}
                    </h3>
                    <p className="mt-3 max-w-xl text-[13.5px] leading-[1.9] text-muted-foreground">
                      {capability.detail}
                    </p>
                  </article>
                );
              })}
            </div>
          </div>
        </section>

        {/* ── 03 Use cases ─────────────────────────────────────────────── */}
        <section id="use-cases" className="scroll-mt-24 border-b border-border">
          <div className="mx-auto w-full max-w-[1320px] px-5 py-16 sm:px-8 sm:py-20 lg:px-10 lg:py-24">
            <SectionHeading
              index="03"
              kicker="Use cases"
              title="先在一个具体的问题上用起来。"
            >
              从已经启用的场景模板出发，或者挑选最接近你问题的那个。每个模板都带着自己的推演角色与规则。
            </SectionHeading>

            <div className="mt-12 grid gap-px overflow-hidden rounded-md border border-border bg-border lg:grid-cols-3">
              {USE_CASES.map((useCase, i) => (
                <article
                  key={useCase.title}
                  className="flex flex-col bg-card p-6 sm:p-8"
                >
                  <div className="flex items-center justify-between gap-3">
                    <span className="font-mono text-[10px] tracking-[0.18em] text-brand">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    <span className="rounded-[3px] border border-border bg-background/70 px-2 py-1 font-mono text-[9.5px] tracking-[0.08em] text-muted-foreground">
                      {useCase.tag}
                    </span>
                  </div>
                  <h3 className="mt-6 font-serif text-[28px] leading-tight tracking-[-0.015em]">
                    {useCase.title}
                  </h3>
                  <p className="mt-3 text-[14px] leading-[1.85] text-foreground/85">
                    {useCase.intro}
                  </p>
                  <ul className="mt-5 space-y-2.5 border-t border-border pt-5">
                    {useCase.points.map((point) => (
                      <li
                        key={point}
                        className="flex items-start gap-2.5 text-[13px] leading-[1.8] text-muted-foreground"
                      >
                        <span
                          aria-hidden="true"
                          className="mt-[9px] h-1 w-1 shrink-0 bg-brand"
                        />
                        {point}
                      </li>
                    ))}
                  </ul>
                  <Link
                    to="/projects"
                    className="group mt-7 inline-flex items-center gap-1.5 self-start border-b border-brand/40 pb-0.5 text-[13px] font-medium text-brand transition-colors hover:border-brand"
                  >
                    {useCase.linkLabel}
                    <ArrowUpRight
                      className="h-3.5 w-3.5 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </Link>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* ── 04 Trust boundary ────────────────────────────────────────── */}
        <section
          id="boundary"
          className="scroll-mt-24 border-b border-border bg-card/50"
        >
          <div className="mx-auto w-full max-w-[1320px] px-5 py-16 sm:px-8 sm:py-20 lg:px-10 lg:py-24">
            <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
              <div className="lg:col-span-5">
                <p className="editorial-kicker flex items-center gap-2.5">
                  <span className="text-brand">04</span>
                  <span aria-hidden="true" className="h-px w-5 bg-border" />
                  Trust boundary
                </p>
                <h2 className="mt-4 font-serif text-[30px] leading-[1.2] tracking-[-0.015em] sm:text-[38px]">
                  它能做的，
                  <br className="hidden sm:block" />
                  和它不做的。
                </h2>
                <p className="mt-5 max-w-md text-[14.5px] leading-[1.9] text-muted-foreground">
                  一个可信的推演工具，首先要说清楚自己的边界。SiliconBox
                  帮你整理依据、比较选择；判断，仍然属于你。
                </p>
                <div className="mt-8 inline-flex -rotate-2 items-center gap-3 border-2 border-brand/50 px-4 py-2.5 font-mono text-[10px] uppercase tracking-[0.2em] text-brand">
                  <span
                    aria-hidden="true"
                    className="h-1.5 w-1.5 rounded-full bg-brand"
                  />
                  Not a forecast · 不作预测
                </div>
              </div>

              <div className="lg:col-span-7">
                <ul className="border-t border-border">
                  {BOUNDARIES.map((boundary, i) => (
                    <li
                      key={boundary.title}
                      className="grid grid-cols-[28px_minmax(0,1fr)] gap-x-4 border-b border-border py-5 sm:grid-cols-[36px_minmax(0,1fr)]"
                    >
                      <span className="pt-1 font-mono text-[10px] tracking-[0.18em] text-brand">
                        {String(i + 1).padStart(2, "0")}
                      </span>
                      <div>
                        <h3 className="font-serif text-[19px] leading-snug tracking-[-0.005em]">
                          {boundary.title}
                        </h3>
                        <p className="mt-1.5 text-[13.5px] leading-[1.85] text-muted-foreground">
                          {boundary.detail}
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
                <p className="mt-5 flex items-start gap-2.5 text-[12.5px] leading-relaxed text-muted-foreground">
                  <ShieldCheck
                    className="mt-0.5 h-4 w-4 shrink-0 text-brand"
                    aria-hidden="true"
                  />
                  它能做的：整理证据、展开分支、标注不确定，把推导过程留在可回看的记录里。
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* ── Closing CTA ──────────────────────────────────────────────── */}
        <section className="hero-wash relative overflow-hidden border-b border-border">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-blueprint opacity-50 mask-fade-radial"
          />
          <div className="relative mx-auto grid w-full max-w-[1320px] gap-8 px-5 py-16 sm:px-8 sm:py-20 lg:grid-cols-12 lg:items-end lg:px-10 lg:py-24">
            <div className="lg:col-span-7">
              <p className="editorial-kicker">Start with the evidence</p>
              <h2 className="mt-4 font-serif text-[32px] leading-[1.2] tracking-[-0.02em] sm:text-[42px]">
                下一次判断，
                <br className="sm:hidden" />
                先把依据摆上桌。
              </h2>
              <p className="mt-4 max-w-xl text-[14.5px] leading-[1.9] text-muted-foreground">
                从一个项目开始：选择场景模板、放入手头已有的材料，然后让推演留下可以核对的记录。
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3 lg:col-span-5 lg:justify-end">
              <Link
                to="/projects?new=1"
                className="group inline-flex h-12 items-center gap-2.5 rounded-md bg-primary px-5 text-[14px] font-medium text-primary-foreground transition-colors hover:bg-primary/90"
              >
                开始一个推演项目
                <ArrowRight
                  className="h-4 w-4 transition-transform group-hover:translate-x-0.5"
                  aria-hidden="true"
                />
              </Link>
              <Link
                to="/scenarios"
                className="inline-flex h-12 items-center gap-2 rounded-md border border-border bg-card/70 px-5 text-[14px] text-foreground transition-colors hover:border-foreground/25 hover:bg-card"
              >
                查看场景模板
              </Link>
            </div>
          </div>
        </section>
      </main>

      {/* ── Footer ─────────────────────────────────────────────────────── */}
      <footer className="bg-background">
        <div className="mx-auto flex w-full max-w-[1320px] flex-col gap-8 px-5 py-10 sm:px-8 lg:flex-row lg:items-start lg:justify-between lg:px-10">
          <div className="max-w-sm">
            <Link
              to="/"
              aria-label="SiliconBox 首页"
              className="inline-flex rounded-sm focus-visible:outline-offset-4"
            >
              <BrandLockup />
            </Link>
            <p className="mt-4 text-[12px] leading-relaxed text-muted-foreground">
              仅反映已登记记录，不代表外部事实核验或结果正确性。
            </p>
          </div>
          <nav
            aria-label="页脚导航"
            className="grid grid-cols-2 gap-x-10 gap-y-2.5 text-[13px] sm:grid-cols-4 lg:gap-x-8"
          >
            {[
              { to: "/projects", label: "项目工作台" },
              { to: "/scenarios", label: "场景模板" },
              { to: "/llm", label: "LLM 配置" },
              { to: "/logs", label: "运行日志" },
            ].map((link) => (
              <Link
                key={link.to}
                to={link.to}
                className="text-muted-foreground transition-colors hover:text-foreground"
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>
        <div className="border-t border-border">
          <div className="mx-auto flex w-full max-w-[1320px] flex-col gap-1.5 px-5 py-4 font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-8 lg:px-10">
            <span>© {year} SiliconBox · Decision Instrument</span>
            <span>证据先于观点 · 不伪造确定性</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
