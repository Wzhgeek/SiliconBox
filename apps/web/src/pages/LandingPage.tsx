import { Fragment } from "react";
import { Link } from "react-router-dom";
import {
  Network, UserPlus, TrendingUp, ArrowRight,
  Layers, Database, MessageSquare, Activity,
  Building2, User as UserIcon, Flag,
} from "lucide-react";

/**
 * 产品落地页 / 封面。视觉以红蓝双色几何品牌为主，独立于工作台主色（绿），
 * 因此内部统一使用任意值 className（如 bg-[#2C5BFF]）以避免污染全局 token。
 */
export default function LandingPage() {
  return (
    <div className="relative min-h-screen w-full overflow-x-hidden bg-white text-slate-900 selection:bg-blue-100">
      <BackgroundDecor />
      <TopNav />
      <main className="relative mx-auto max-w-[1360px] px-6 pt-6 pb-16 lg:px-8">
        <Hero />
        <Pipeline />
      </main>
    </div>
  );
}

/* ─────────────────── Decoration ─────────────────── */

function BackgroundDecor() {
  return (
    <>
      {/* 顶部柔和蓝色渐变 */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-[640px] bg-gradient-to-b from-[#EEF3FF] via-white to-white"
      />
      {/* 右上模糊光斑 */}
      <div
        aria-hidden
        className="pointer-events-none absolute right-[-160px] top-[-120px] h-[420px] w-[420px] rounded-full bg-[#3B5BFF]/12 blur-3xl"
      />
      {/* 左下模糊光斑 */}
      <div
        aria-hidden
        className="pointer-events-none absolute left-[-120px] top-[260px] h-[360px] w-[360px] rounded-full bg-[#FF4B5C]/10 blur-3xl"
      />
    </>
  );
}

/* ─────────────────── Top Navigation ─────────────────── */

function TopNav() {
  return (
    <header className="relative">
      <div className="mx-auto flex h-16 max-w-[1280px] items-center justify-between px-6 lg:px-10">
        <Link to="/" className="flex items-center gap-2">
          <BrandLogoMark />
          <span className="text-[19px] font-semibold tracking-tight text-slate-900">
            Silicon Sandbox
          </span>
        </Link>

        <nav className="hidden items-center gap-9 text-[15px] font-medium text-slate-700 md:flex">
          <a className="transition-colors hover:text-slate-900" href="#capabilities">产品能力</a>
          <a className="transition-colors hover:text-slate-900" href="#scenarios">应用场景</a>
          <a className="transition-colors hover:text-slate-900" href="#pipeline">解决方案</a>
          <a className="transition-colors hover:text-slate-900" href="#docs">文档</a>
        </nav>

        <Link
          to="/projects"
          className="inline-flex h-10 items-center justify-center rounded-lg bg-[#2C5BFF] px-5 text-[14px] font-medium text-white shadow-[0_6px_18px_-6px_rgba(44,91,255,0.55)] transition-all hover:-translate-y-px hover:bg-[#1E48E0]"
        >
          立即体验
        </Link>
      </div>
    </header>
  );
}

function BrandLogoMark() {
  return (
    <svg
      width="34"
      height="30"
      viewBox="0 0 34 30"
      fill="none"
      aria-hidden
      className="shrink-0"
    >
      <path
        d="M2 3.4 L13.6 3.4 L8.5 12.4 L17 12.4 L7.4 26.6 L11.8 17.6 L3 17.6 Z"
        fill="#E5343F"
      />
      <path
        d="M16.6 5.6 L30 5.6 L22.6 14.6 L29 14.6 L19.4 28.6 L24.4 18.4 L17.4 18.4 Z"
        fill="#2C5BFF"
      />
    </svg>
  );
}

/* ─────────────────── Hero ─────────────────── */

function Hero() {
  return (
    <section className="grid grid-cols-1 items-start gap-10 pt-4 lg:grid-cols-12 lg:gap-4">
      {/* Left column - 继续左收，让右侧图谱完整展开 */}
      <div className="lg:col-span-3 lg:-ml-4">
        <div className="inline-flex items-center gap-2 rounded-full border border-[#FFD7DA] bg-[#FFF1F2] px-3 py-1 text-[13px] font-medium text-[#E5343F]">
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#E5343F]" />
          Silicon Sandbox
        </div>

        <h1 className="mt-6 text-[44px] font-extrabold leading-[1.18] tracking-tight text-slate-900 lg:w-[430px] lg:text-[52px]">
          <span className="text-[#E5343F]">图谱推演</span>驱动的
          <br />
          分析工作台
        </h1>

        <p className="mt-5 max-w-[430px] text-[15px] leading-7 text-slate-500 lg:w-[430px]">
          面向案件推理与舆情推演，将材料整理、图谱抽取、角色生成、
          仿真推演与报告交付串成完整流程。
        </p>

        <div className="mt-7 flex items-center gap-3">
          <Link
            to="/projects"
            className="inline-flex h-11 items-center justify-center rounded-lg bg-[#2C5BFF] px-6 text-[14px] font-medium text-white shadow-[0_10px_24px_-10px_rgba(44,91,255,0.6)] transition-all hover:-translate-y-px hover:bg-[#1E48E0]"
          >
            立即体验
          </Link>
          <a
            href="#pipeline"
            className="inline-flex h-11 items-center justify-center rounded-lg border border-[#2C5BFF]/40 bg-white px-6 text-[14px] font-medium text-[#2C5BFF] transition-colors hover:border-[#2C5BFF] hover:bg-[#F4F7FF]"
          >
            查看方案
          </a>
        </div>

        <div className="mt-9 grid grid-cols-3 gap-3 lg:w-[430px]">
          <FeatureMini
            icon={<Network className="h-4 w-4" />}
            iconBg="#EEF3FF"
            iconFg="#2C5BFF"
            title="图谱抽取"
            desc={"实体、关系、时间线\n一体化生成"}
          />
          <FeatureMini
            icon={<UserPlus className="h-4 w-4" />}
            iconBg="#F1ECFF"
            iconFg="#7C5BFF"
            title="角色生成"
            desc={"基于抽取结果\n初始化 Agent"}
          />
          <FeatureMini
            icon={<TrendingUp className="h-4 w-4" />}
            iconBg="#EEF3FF"
            iconFg="#2C5BFF"
            title="模拟推演"
            desc={"多轮仿真，观察关系\n演化与关键事件"}
          />
        </div>
      </div>

      {/* Right column: graph viz - 扩到 9 列 */}
      <div className="lg:col-span-9">
        <GraphPreview />
      </div>
    </section>
  );
}

function FeatureMini({
  icon, iconBg, iconFg, title, desc,
}: {
  icon: React.ReactNode;
  iconBg: string;
  iconFg: string;
  title: string;
  desc: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-[0_2px_6px_-3px_rgba(15,23,42,0.06)]">
      <div className="flex items-center gap-2">
        <span
          className="inline-flex h-6 w-6 items-center justify-center rounded-md"
          style={{ backgroundColor: iconBg, color: iconFg }}
        >
          {icon}
        </span>
        <span className="text-[13.5px] font-semibold text-slate-900">{title}</span>
      </div>
      <p className="mt-2 whitespace-pre-line text-[12px] leading-5 text-slate-500">{desc}</p>
    </div>
  );
}

/* ─────────────────── Graph Preview (right hero) ─────────────────── */

function GraphPreview() {
  return (
    <div className="relative h-[460px] w-full">
      {/* dotted grid bg */}
      <div
        aria-hidden
        className="absolute inset-0 rounded-2xl"
        style={{
          backgroundImage:
            "radial-gradient(rgba(44, 91, 255, 0.16) 1px, transparent 1px)",
          backgroundSize: "18px 18px",
        }}
      />

      {/* edges + nodes svg - viewBox 高度同步压缩到 460，内容整体向左平移 30 单位 */}
      <svg
        viewBox="0 0 720 460"
        preserveAspectRatio="xMidYMid slice"
        className="absolute inset-0 h-full w-full"
        aria-hidden
      >
        <defs>
          <linearGradient id="redPath" x1="0" x2="1" y1="0" y2="0">
            <stop offset="0%" stopColor="#E5343F" />
            <stop offset="100%" stopColor="#A23BFF" />
          </linearGradient>
          <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FF7A85" stopOpacity="0.7" />
            <stop offset="100%" stopColor="#FF7A85" stopOpacity="0" />
          </radialGradient>
        </defs>

        <g transform="translate(-30 0)">
          {/* Core glow */}
          <circle cx="438" cy="240" r="64" fill="url(#coreGlow)" />

          {/* Gray edges (curved) */}
          <g
            fill="none"
            stroke="#C9D2E6"
            strokeWidth="1.4"
            strokeLinecap="round"
          >
            <path d="M 280 240 Q 360 220 438 240" />
            <path d="M 438 240 Q 520 180 600 200" />
            <path d="M 438 240 Q 520 300 580 340" />
            <path d="M 438 240 Q 410 340 380 390" />
            <path d="M 438 240 Q 460 330 470 400" />
            <path d="M 280 240 Q 320 180 360 140" />
            <path d="M 360 140 Q 400 120 460 110" />
            <path d="M 600 200 Q 640 230 660 270" />
            <path d="M 380 390 Q 420 405 470 400" />
            <path d="M 580 340 Q 620 310 660 270" />
          </g>

          {/* Highlighted recommended path (red→purple) */}
          <g fill="none" strokeWidth="2.4" strokeLinecap="round">
            <path d="M 438 240 Q 530 160 620 120" stroke="url(#redPath)" />
          </g>

          {/* Small anonymous nodes */}
          {[
            { x: 360, y: 140 },
            { x: 460, y: 110 },
            { x: 560, y: 180 },
            { x: 660, y: 270 },
            { x: 580, y: 340 },
            { x: 470, y: 340 },
            { x: 320, y: 180 },
            { x: 350, y: 300 },
            { x: 240, y: 300 },
          ].map((p, i) => (
            <g key={i}>
              <circle
                cx={p.x}
                cy={p.y}
                r="11"
                fill="#FFFFFF"
                stroke="#B8C4DE"
                strokeWidth="1.2"
              />
              <circle cx={p.x} cy={p.y - 2} r="3" fill="#B8C4DE" />
              <path
                d={`M ${p.x - 4} ${p.y + 4} Q ${p.x} ${p.y + 1} ${p.x + 4} ${p.y + 4}`}
                stroke="#B8C4DE"
                strokeWidth="1.2"
                fill="none"
              />
            </g>
          ))}

          {/* Recommended path endpoint (red dot) */}
          <circle cx="620" cy="120" r="7" fill="#E5343F" />
          <circle
            cx="620"
            cy="120"
            r="14"
            fill="none"
            stroke="#E5343F"
            strokeOpacity="0.35"
            strokeWidth="2"
          />

          {/* Core person node (red) */}
          <g>
            <circle cx="438" cy="240" r="28" fill="#E5343F" />
            <circle cx="438" cy="234" r="7" fill="#fff" />
            <path
              d="M 425 254 Q 438 244 451 254"
              stroke="#fff"
              strokeWidth="2.6"
              fill="none"
              strokeLinecap="round"
            />
          </g>

          {/* Edge labels along main routes */}
          <EdgeLabel x={362} y={224} text="合作关系" />
          <EdgeLabel x={520} y={210} text="通信联系" />
          <EdgeLabel x={530} y={290} text="对立关系" />
          <EdgeLabel x={400} y={338} text="上下级关系" />
          <EdgeLabel x={550} y={120} text="合作关系" />
          <EdgeLabel x={460} y={138} text="关联企业" />
          <EdgeLabel x={618} y={176} text="同时出现" />
        </g>
      </svg>

      {/* Floating knowledge cards - 配合图谱左移 30 单位整体向左 */}
      <KnowledgeCard
        className="absolute left-[30%] top-[2%]"
        icon="corp"
        title="关联企业 A"
        subtitle="企业"
        rows={[
          ["注册资本", "5000万"],
          ["成立时间", "2016-06-12"],
        ]}
      />
      <KnowledgeCard
        className="absolute left-[8%] top-[40%]"
        icon="person"
        title="关键人物 B"
        subtitle="角色"
        rows={[
          ["职位", "运营总监"],
          ["关联度", "0.66"],
        ]}
      />
      <KnowledgeCard
        className="absolute left-[58%] top-[42%]"
        icon="person"
        title="关联人物 C"
        subtitle="角色"
        rows={[
          ["职位", "财务负责人"],
          ["关联度", "0.78"],
        ]}
      />
      <KnowledgeCard
        className="absolute left-[46%] top-[68%]"
        icon="corp"
        title="关联企业 D"
        subtitle="企业"
        rows={[
          ["注册资本", "2000万"],
          ["成立时间", "2020-03-21"],
        ]}
      />
      <KnowledgeCard
        className="absolute left-[24%] top-[68%]"
        icon="event"
        title="事件节点 X"
        subtitle="事件"
        rows={[
          ["时间", "2023-07-18"],
          ["影响度", "0.92"],
        ]}
      />

      {/* "核心人物" tag - 跟随核心节点位置（图谱左移后约 49%） */}
      <div className="absolute left-[49%] top-[42%] -translate-x-1/2 rounded-full bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-900 shadow-[0_2px_8px_rgba(15,23,42,0.06)] ring-1 ring-slate-200">
        核心人物
      </div>

      {/* 浮卡作为图层叠加在图谱之上：半透明 + backdrop-blur，背后节点能透出 */}
      <FloatingInsight
        className="absolute right-3 top-3 w-[212px]"
        title="推演路径 03"
        badge="高可推性"
      />
      <FloatingChart className="absolute right-3 bottom-3 w-[212px]" />
    </div>
  );
}

function EdgeLabel({ x, y, text }: { x: number; y: number; text: string }) {
  return (
    <g>
      <rect
        x={x - 28}
        y={y - 9}
        width="56"
        height="18"
        rx="9"
        fill="white"
        stroke="#E2E8F0"
      />
      <text
        x={x}
        y={y + 4}
        textAnchor="middle"
        className="fill-slate-700 text-[10px] font-medium"
      >
        {text}
      </text>
    </g>
  );
}

function KnowledgeCard({
  className, icon, title, subtitle, rows,
}: {
  className?: string;
  icon: "corp" | "person" | "event";
  title: string;
  subtitle: string;
  rows: [string, string][];
}) {
  const Icon = icon === "corp" ? Building2 : icon === "event" ? Flag : UserIcon;
  const tone =
    icon === "corp"
      ? "bg-[#EEF3FF] text-[#2C5BFF]"
      : icon === "event"
        ? "bg-[#FFF1F2] text-[#E5343F]"
        : "bg-[#F1ECFF] text-[#7C5BFF]";
  return (
    <div
      className={
        "z-10 w-[180px] rounded-xl border border-slate-200 bg-white p-3 shadow-[0_8px_24px_-12px_rgba(15,23,42,0.18)] " +
        (className ?? "")
      }
    >
      <div className="flex items-center gap-2">
        <span className={`inline-flex h-7 w-7 items-center justify-center rounded-md ${tone}`}>
          <Icon className="h-4 w-4" />
        </span>
        <div className="flex-1">
          <div className="text-[12.5px] font-semibold leading-tight text-slate-900">{title}</div>
          <div className="text-[10.5px] text-slate-400">{subtitle}</div>
        </div>
      </div>
      <div className="mt-2 space-y-1">
        {rows.map(([k, v]) => (
          <div key={k} className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">{k}</span>
            <span className="font-medium text-slate-700">{v}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function FloatingInsight({
  className, title, badge,
}: {
  className?: string;
  title: string;
  badge: string;
}) {
  return (
    <div
      className={
        "z-20 rounded-xl border border-slate-200 bg-white/85 p-3 shadow-[0_12px_30px_-12px_rgba(15,23,42,0.18)] backdrop-blur-md " +
        (className ?? "")
      }
    >
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-semibold text-slate-900">{title}</span>
        <span className="rounded-md bg-[#FFF1F2] px-1.5 py-0.5 text-[10.5px] font-medium text-[#E5343F]">
          {badge}
        </span>
      </div>
      <div className="mt-2 flex items-center justify-between">
        <span className="text-[11px] text-slate-400">置信度</span>
        <span className="text-[15px] font-semibold text-slate-900">87%</span>
      </div>
      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div className="h-full w-[87%] rounded-full bg-gradient-to-r from-[#E5343F] to-[#A23BFF]" />
      </div>
      <div className="mt-3 text-[11px] font-medium text-slate-500">关键事件链</div>
      <ul className="mt-1.5 space-y-1.5">
        {[
          ["事件节点 X", "2023-07-18"],
          ["资金链事件", "2023-07-25"],
          ["关联企业介入", "2023-08-02"],
          ["舆情发酵", "2023-08-10"],
        ].map(([name, date]) => (
          <li key={name} className="flex items-center justify-between text-[10.5px]">
            <span className="flex items-center gap-1.5 text-slate-600">
              <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#2C5BFF]" />
              {name}
            </span>
            <span className="text-slate-400">{date}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function FloatingChart({ className }: { className?: string }) {
  return (
    <div
      className={
        "z-20 rounded-xl bg-[#0E1430]/[0.92] p-3 text-white shadow-[0_18px_40px_-16px_rgba(15,23,42,0.45)] backdrop-blur-md " +
        (className ?? "")
      }
    >
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-semibold">推演洞察</span>
        <span className="inline-flex items-center gap-1 rounded-md bg-white/10 px-1.5 py-0.5 text-[10.5px] text-white/80">
          <Activity className="h-3 w-3" /> AI 分析中
        </span>
      </div>
      <svg viewBox="0 0 220 60" className="mt-2 h-[60px] w-full">
        <defs>
          <linearGradient id="chartFill" x1="0" x2="0" y1="0" y2="1">
            <stop stopColor="#617BFF" />
            <stop offset="1" stopColor="#617BFF" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path
          d="M 0 44 C 24 30 36 34 56 22 C 84 6 96 30 118 20 C 150 6 164 16 190 8 C 204 4 214 6 220 2 L 220 60 L 0 60 Z"
          fill="url(#chartFill)"
          opacity="0.5"
        />
        <path
          d="M 0 44 C 24 30 36 34 56 22 C 84 6 96 30 118 20 C 150 6 164 16 190 8 C 204 4 214 6 220 2"
          fill="none"
          stroke="#7EA1FF"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
      </svg>
      <div className="mt-2 grid grid-cols-3 gap-2">
        {[
          ["节点", "42", "blue"],
          ["关系", "87", "purple"],
          ["风险", "12", "red"],
        ].map(([label, value, tone]) => (
          <div key={label} className="rounded-lg bg-white/[0.08] p-2">
            <div className="text-[10px] text-white/45">{label}</div>
            <div
              className={
                "mt-0.5 text-[15px] font-semibold " +
                (tone === "red"
                  ? "text-[#FF6B7A]"
                  : tone === "purple"
                    ? "text-[#B8A6FF]"
                    : "text-[#7EA1FF]")
              }
            >
              {value}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
/* ─────────────────── Pipeline (bottom) ─────────────────── */

function Pipeline() {
  return (
    <section
      id="pipeline"
      className="mt-12 grid grid-cols-1 gap-6 lg:grid-cols-12"
    >
      {/* 左：端到端流程。step 以 flex-1 平铺，不再出现水平滚动。 */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-[0_2px_10px_-4px_rgba(15,23,42,0.06)] lg:col-span-8">
        <div className="text-[14px] font-semibold text-slate-900">端到端工作流程</div>
        <div className="mt-4 flex items-stretch gap-2 lg:gap-2.5">
          {PIPELINE_STEPS.map((step, i) => (
            <Fragment key={step.title}>
              <PipelineStep
                step={step}
                accent={STEP_ACCENTS[i % STEP_ACCENTS.length]}
              />
              {i < PIPELINE_STEPS.length - 1 && (
                <ArrowRight className="h-4 w-4 shrink-0 self-center text-slate-300" />
              )}
            </Fragment>
          ))}
        </div>
      </div>

      {/* 右：3 张特性卡。 */}
      <div className="grid grid-cols-3 gap-3 lg:col-span-4">
        <CapabilityCard
          icon={<Layers className="h-6 w-6" />}
          color="#2C5BFF"
          bg="#EEF3FF"
          title="多场景模板"
          subtitle="开箱即用"
        />
        <CapabilityCard
          icon={<Database className="h-6 w-6" />}
          color="#2C5BFF"
          bg="#EEF3FF"
          title="Neo4j 图谱"
          subtitle="高性能存储"
        />
        <CapabilityCard
          icon={<MessageSquare className="h-6 w-6" />}
          color="#7C5BFF"
          bg="#F1ECFF"
          title="报告问答"
          subtitle="智能问答"
        />
      </div>
    </section>
  );
}

const PIPELINE_STEPS = [
  {
    title: "材料管理",
    desc: "多源材料接入\n统一管理与标注",
    Icon: () => (
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M4 4h10l4 4v12H4z" strokeLinejoin="round" />
        <path d="M14 4v4h4" />
      </svg>
    ),
  },
  {
    title: "图谱抽取",
    desc: "实体关系抽取\n时间统一化生成",
    Icon: () => <Network className="h-5 w-5" />,
  },
  {
    title: "角色生成",
    desc: "基于图谱结果\n初始化智能体",
    Icon: () => <UserPlus className="h-5 w-5" />,
  },
  {
    title: "模拟推演",
    desc: "多轮仿真演化\n到关系演化路径",
    Icon: () => <TrendingUp className="h-5 w-5" />,
  },
  {
    title: "报告交付",
    desc: "自动生成报告\n支持问答与导出",
    Icon: () => (
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2">
        <rect x="5" y="3" width="14" height="18" rx="2" />
        <path d="M9 8h6M9 12h6M9 16h4" strokeLinecap="round" />
      </svg>
    ),
  },
];

const STEP_ACCENTS = [
  { fg: "#E5343F", bg: "#FFF1F2" },
  { fg: "#2C5BFF", bg: "#EEF3FF" },
  { fg: "#7C5BFF", bg: "#F1ECFF" },
  { fg: "#2C5BFF", bg: "#EEF3FF" },
  { fg: "#E5343F", bg: "#FFF1F2" },
];

function PipelineStep({
  step, accent,
}: {
  step: typeof PIPELINE_STEPS[number];
  accent: { fg: string; bg: string };
}) {
  return (
    <div className="flex min-w-0 flex-1 items-center gap-2 rounded-xl border border-slate-200 bg-white px-2.5 py-2.5">
      <span
        className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg"
        style={{ backgroundColor: accent.bg, color: accent.fg }}
      >
        <step.Icon />
      </span>
      <div className="min-w-0">
        <div className="text-[13px] font-semibold leading-tight text-slate-900">{step.title}</div>
        <div className="mt-1 whitespace-pre-line text-[10.5px] leading-4 text-slate-500">
          {step.desc}
        </div>
      </div>
    </div>
  );
}

function CapabilityCard({
  icon, color, bg, title, subtitle,
}: {
  icon: React.ReactNode;
  color: string;
  bg: string;
  title: string;
  subtitle: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-slate-200 bg-white px-3 py-4 text-center shadow-[0_2px_10px_-4px_rgba(15,23,42,0.06)]">
      <span
        className="inline-flex h-11 w-11 items-center justify-center rounded-xl"
        style={{ backgroundColor: bg, color }}
      >
        {icon}
      </span>
      <div className="mt-2 text-[13px] font-semibold text-slate-900">{title}</div>
      <div className="mt-0.5 text-[11px] text-slate-400">{subtitle}</div>
    </div>
  );
}
