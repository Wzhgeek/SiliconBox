import { Fragment } from "react";
import { Link } from "react-router-dom";
import {
  Network, UserPlus, TrendingUp, ArrowRight,
  Layers, Database, MessageSquare, Activity,
  Building2, User as UserIcon, Flag,
  GitBranch, Clock, MapPin, Workflow,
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
      <main className="relative mx-auto max-w-[1360px] px-6 pt-4 pb-10 lg:px-8">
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
          <button onClick={() => document.getElementById("pipeline")?.scrollIntoView({ behavior: "smooth" })} className="transition-colors hover:text-slate-900">解决方案</button>
          <a className="transition-colors hover:text-slate-900" href="#docs">文档</a>
        </nav>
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
    <section className="grid grid-cols-1 items-start gap-6 pt-2 lg:grid-cols-12 lg:gap-4">
      {/* Left column - 继续左收，让右侧图谱完整展开 */}
      <div className="lg:col-span-3 lg:-ml-4">
        <div className="inline-flex items-center gap-2 rounded-full border border-[#FFD7DA] bg-[#FFF1F2] px-3 py-1 text-[13px] font-medium text-[#E5343F]">
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#E5343F]" />
          Silicon Sandbox
        </div>

        <h1 className="mt-4 text-[38px] font-extrabold leading-[1.15] tracking-tight text-slate-900 lg:w-[430px] lg:text-[46px]">
          <span className="text-[#E5343F]">图谱推演</span>驱动的
          <br />
          分析工作台
        </h1>

        <p className="mt-3 max-w-[430px] text-[14px] leading-6 text-slate-500 lg:w-[430px]">
          面向案件推理与舆情推演，将材料整理、图谱抽取、角色生成、
          仿真推演与报告交付串成完整流程。
        </p>

        <div className="mt-5 flex items-center gap-3">
          <Link
            to="/projects"
            className="inline-flex h-11 items-center justify-center rounded-lg bg-[#2C5BFF] px-6 text-[14px] font-medium text-white shadow-[0_10px_24px_-10px_rgba(44,91,255,0.6)] transition-all hover:-translate-y-px hover:bg-[#1E48E0]"
          >
            立即体验
          </Link>
          <button
            onClick={() => document.getElementById("pipeline")?.scrollIntoView({ behavior: "smooth" })}
            className="inline-flex h-11 items-center justify-center rounded-lg border border-[#2C5BFF]/40 bg-white px-6 text-[14px] font-medium text-[#2C5BFF] transition-colors hover:border-[#2C5BFF] hover:bg-[#F4F7FF]"
          >
            查看方案
          </button>
        </div>

        {/* 图谱核心能力 */}
        <div className="mt-6 lg:w-[430px]">
          <div className="mb-2 text-[13px] font-semibold tracking-wide text-slate-400 uppercase">图谱核心能力</div>
          <div className="grid grid-cols-2 gap-2">
            {GRAPH_CAPABILITIES.map((cap) => (
              <GraphCapabilityItem key={cap.title} cap={cap} />
            ))}
          </div>
        </div>
      </div>

      {/* Right column: graph viz - 扩到 9 列 */}
      <div className="lg:col-span-9">
        <GraphPreview />
      </div>
    </section>
  );
}

const GRAPH_CAPABILITIES = [
  {
    icon: GitBranch,
    title: "多维关系穿透",
    desc: "资金、股权、人员、通信等多维关系自动交叉关联，逐层穿透隐藏链条",
    color: "#2C5BFF",
    bg: "#EEF3FF",
  },
  {
    icon: Clock,
    title: "时序因果推理",
    desc: "按时间轴排列关键事件，自动识别因果链条与异常时序模式",
    color: "#E5343F",
    bg: "#FFF1F2",
  },
  {
    icon: MapPin,
    title: "时空轨迹重叠",
    desc: "地理信息与时间窗口叠加分析，发现人员与事件的时空交汇点",
    color: "#7C5BFF",
    bg: "#F1ECFF",
  },
  {
    icon: Workflow,
    title: "动态图谱演化",
    desc: "推演过程中图谱实时变化，追踪关系强度消长与结构演变",
    color: "#2C5BFF",
    bg: "#EEF3FF",
  },
];

function GraphCapabilityItem({ cap }: { cap: typeof GRAPH_CAPABILITIES[number] }) {
  const Icon = cap.icon;
  return (
    <div className="flex flex-col gap-1.5 rounded-xl border border-slate-200/80 bg-white/70 p-2.5 backdrop-blur-sm transition-all hover:border-slate-300 hover:bg-white hover:shadow-[0_4px_16px_-6px_rgba(15,23,42,0.1)]">
      <span
        className="inline-flex h-7 w-7 items-center justify-center rounded-lg"
        style={{ backgroundColor: cap.bg, color: cap.color }}
      >
        <Icon className="h-3.5 w-3.5" />
      </span>
      <div className="text-[12.5px] font-semibold text-slate-900">{cap.title}</div>
      <p className="text-[11px] leading-[15px] text-slate-500">{cap.desc}</p>
    </div>
  );
}

/* ─────────────────── Graph Preview (right hero) ─────────────────── */

function GraphPreview() {
  /**
   * 5 张知识卡 = 图谱中 5 个关键节点（卡把节点盖住，卡本身即节点的视觉呈现）。
   * CARD_ANCHORS 是每张卡在 SVG viewBox(880x620) 中对应的「节点锚点」——
   * 即卡面向图谱中心一侧的中点，所有与该节点相连的边都终止于此，
   * 视觉上看起来像边「从核心延伸进入卡片」。
   */
  const CARD_ANCHORS = {
    A: { x: 180, y: 120 },   // 关联企业 A ── 左上卡底边中点
    B: { x: 220, y: 282 },   // 关键人物 B ── 左中卡右边中点
    C: { x: 546, y: 320 },   // 关键人物 C ── 右中卡左边中点
    D: { x: 480, y: 513 },   // 关联企业 D ── 下中卡顶边中点
    X: { x: 233, y: 513 },   // 事件节点 X ── 下左卡顶边中点
  };

  // 次要人物/实体（不作为知识卡展示，仅提供图谱上下文密度）
  const BLUE_PERSON_NODES = [
    { cx: 700, cy: 250 },    // 右上：推演路径延伸方向的相关人
    { cx: 440, cy: 445 },    // 核心下方：另一关联人
    { cx: 140, cy: 390 },    // 左下：B / X 之间的关联
  ];

  // 背景匿名节点（灰色人形，增加图谱密度）
  const ANON_NODES = [
    { cx: 90, cy: 220, dim: true },
    { cx: 290, cy: 80, dim: true },
    { cx: 540, cy: 90 },
    { cx: 830, cy: 320 },
    { cx: 780, cy: 420 },
    { cx: 620, cy: 450 },
    { cx: 370, cy: 490, dim: true },
    { cx: 80, cy: 460, dim: true },
  ];

  return (
    <div className="relative h-[420px] w-full overflow-hidden rounded-2xl">
      {/* 背景点阵 */}
      <div
        aria-hidden
        className="absolute inset-0 rounded-2xl"
        style={{
          backgroundImage:
            "radial-gradient(rgba(44, 91, 255, 0.14) 1px, transparent 1px)",
          backgroundSize: "18px 18px",
        }}
      />

      <svg
        viewBox="0 0 880 620"
        preserveAspectRatio="xMidYMid meet"
        className="absolute inset-0 h-full w-full"
        aria-hidden
      >
        <defs>
          <linearGradient id="redPath" x1="0" x2="1" y1="1" y2="0">
            <stop offset="0%" stopColor="#FF2E44" />
            <stop offset="55%" stopColor="#A23BFF" />
            <stop offset="100%" stopColor="#FF2E44" />
          </linearGradient>
          <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FF7A85" stopOpacity="0.55" />
            <stop offset="100%" stopColor="#FF7A85" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="purpleGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#A23BFF" stopOpacity="0.85" />
            <stop offset="100%" stopColor="#A23BFF" stopOpacity="0" />
          </radialGradient>
          <marker id="arrowBlue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#2C5BFF" />
          </marker>
        </defs>

        {/* 背景同心圆（以核心为圆心，渲染科技感） */}
        <g fill="none" stroke="#C7D4EF" strokeWidth="0.8" opacity="0.42">
          <circle cx="400" cy="310" r="80" strokeDasharray="2 4" />
          <circle cx="400" cy="310" r="150" strokeDasharray="2 4" />
          <circle cx="400" cy="310" r="230" strokeDasharray="2 4" />
        </g>

        {/* 背景纹理：几条很淡的虚线 */}
        <g stroke="#A8BBE6" strokeWidth="0.9" strokeDasharray="4 5" opacity="0.38" fill="none">
          <path d="M 90 220 Q 180 260 220 282" />
          <path d="M 290 80 Q 380 100 540 90" />
          <path d="M 830 320 Q 780 380 620 450" />
          <path d="M 80 460 Q 150 470 233 513" />
        </g>

        {/* ======== 主关系边（核心 → 5 张卡），实线蓝色 + 箭头 ======== */}
        <g fill="none" stroke="#2C5BFF" strokeWidth="1.9" strokeLinecap="round">
          <path d="M 400 310 Q 290 200 180 120" markerEnd="url(#arrowBlue)" />
          <path d="M 400 310 Q 310 290 220 282" markerEnd="url(#arrowBlue)" />
          <path d="M 400 310 Q 475 312 546 320" markerEnd="url(#arrowBlue)" />
          <path d="M 400 310 Q 445 410 480 513" markerEnd="url(#arrowBlue)" />
          <path d="M 400 310 Q 315 410 233 513" markerEnd="url(#arrowBlue)" />
        </g>

        {/* ======== 次要关系（卡 ↔ 卡），虚线淡蓝色 ======== */}
        <g fill="none" stroke="#7BA2F0" strokeWidth="1.3" strokeDasharray="5 5" strokeLinecap="round" opacity="0.72">
          <path d="M 180 120 Q 170 210 220 282" />
          <path d="M 546 320 Q 520 420 480 513" />
          <path d="M 220 282 Q 200 400 233 513" />
        </g>

        {/* ======== 红→紫高亮推演路径（核心 → 目标靶圈） ======== */}
        <g fill="none" strokeLinecap="round">
          <path d="M 400 310 Q 500 230 620 170" stroke="url(#redPath)" strokeWidth="3.6" opacity="0.92" />
          <path d="M 620 170 Q 680 140 720 110" stroke="url(#redPath)" strokeWidth="3.6" opacity="0.92" />
          <path d="M 720 110 L 760 92" stroke="#FF2E44" strokeWidth="4" />
        </g>

        {/* ======== 右上目标靶圈 ======== */}
        <g>
          <circle cx="780" cy="82" r="52" fill="none" stroke="#FF2E44" strokeOpacity="0.18" strokeWidth="1" strokeDasharray="3 3" />
          <circle cx="780" cy="82" r="36" fill="none" stroke="#FF2E44" strokeOpacity="0.32" strokeWidth="1" strokeDasharray="2 2" />
          <circle cx="780" cy="82" r="22" fill="none" stroke="#FF2E44" strokeOpacity="0.55" strokeWidth="1.2" />
          <circle cx="780" cy="82" r="13" fill="#FF2E44" fillOpacity="0.12" />
          <circle cx="780" cy="82" r="9" fill="#FF2E44" />
        </g>

        {/* 核心光晕 */}
        <circle cx="400" cy="310" r="90" fill="url(#coreGlow)" />

        {/* 紫色中继节点（沿高亮推演路径） */}
        {[
          { cx: 470, cy: 260 },
          { cx: 560, cy: 210 },
          { cx: 620, cy: 170 },
          { cx: 720, cy: 110 },
        ].map((p, i) => (
          <g key={`purple-${i}`}>
            <circle cx={p.cx} cy={p.cy} r="14" fill="url(#purpleGlow)" />
            <circle cx={p.cx} cy={p.cy} r="7" fill="#A23BFF" />
            <circle cx={p.cx} cy={p.cy} r="3" fill="#fff" />
          </g>
        ))}

        {/* 蓝色人物节点（上下文关联） */}
        {BLUE_PERSON_NODES.map((p, i) => (
          <g key={`blue-${i}`}>
            <circle cx={p.cx} cy={p.cy} r="22" fill="#fff" stroke="#0B63FF" strokeOpacity="0.2" strokeWidth="1.5" />
            <circle cx={p.cx} cy={p.cy} r="17" fill="#2C5BFF" />
            <circle cx={p.cx} cy={p.cy - 3} r="4.5" fill="#fff" />
            <path
              d={`M ${p.cx - 7} ${p.cy + 8} Q ${p.cx} ${p.cy + 2} ${p.cx + 7} ${p.cy + 8}`}
              stroke="#fff"
              strokeWidth="2.2"
              fill="none"
              strokeLinecap="round"
            />
          </g>
        ))}

        {/* 匿名小节点（背景密度） */}
        {ANON_NODES.map((p, i) => (
          <g key={`anon-${i}`} opacity={p.dim ? 0.5 : 0.85}>
            <circle cx={p.cx} cy={p.cy} r="11" fill="#fff" stroke="#B8C4DE" strokeWidth="1.2" />
            <circle cx={p.cx} cy={p.cy - 2} r="3" fill="#B8C4DE" />
            <path
              d={`M ${p.cx - 4} ${p.cy + 4} Q ${p.cx} ${p.cy + 1} ${p.cx + 4} ${p.cy + 4}`}
              stroke="#B8C4DE"
              strokeWidth="1.2"
              fill="none"
            />
          </g>
        ))}

        {/* 5 张卡对应的节点锚点（圆点 + 白描边，暗示此处是图谱节点） */}
        {Object.values(CARD_ANCHORS).map((p, i) => (
          <g key={`anchor-${i}`}>
            <circle cx={p.x} cy={p.y} r="7" fill="#2C5BFF" />
            <circle cx={p.x} cy={p.y} r="3" fill="#fff" />
          </g>
        ))}

        {/* 核心红色人物节点 */}
        <g>
          <circle cx="400" cy="310" r="38" fill="#FF2E44" />
          <circle cx="400" cy="310" r="46" fill="none" stroke="#FF2E44" strokeOpacity="0.25" strokeWidth="2" />
          <circle cx="400" cy="302" r="10" fill="#fff" />
          <path d="M 384 328 Q 400 314 416 328" stroke="#fff" strokeWidth="3" fill="none" strokeLinecap="round" />
        </g>

        {/* 主关系边的标签 */}
        <EdgeLabel x={262} y={175} text="资金关联" />
        <EdgeLabel x={360} y={222} text="股权穿透" />
        <EdgeLabel x={600} y={232} text="通信轨迹" />
        <EdgeLabel x={312} y={296} text="人员流动" />
        <EdgeLabel x={475} y={298} text="交易往来" />
        <EdgeLabel x={458} y={418} text="时空重叠" />
        <EdgeLabel x={316} y={418} text="因果链条" width={68} />

        {/* "核心人物" 标签 */}
        <g>
          <rect x="358" y="358" width="84" height="22" rx="11" fill="white" stroke="#E2E8F0" />
          <text x="400" y="374" textAnchor="middle" className="fill-slate-900 text-[12px] font-semibold">核心人物</text>
        </g>
      </svg>

      {/* 5 张知识卡（= 图谱 5 个关键节点的视觉呈现，盖住锚点） */}
      <KnowledgeCard
        className="absolute left-[8%] top-[1%]"
        icon="corp"
        title="关联企业 A"
        subtitle="企业"
        rows={[
          ["注册资本", "5000万"],
          ["成立时间", "2018-06-12"],
        ]}
      />
      <KnowledgeCard
        className="absolute left-[6%] top-[38%]"
        icon="person"
        title="关键人物 B"
        subtitle="角色"
        rows={[
          ["职位", "运营总监"],
          ["关联度", "0.86"],
        ]}
      />
      <KnowledgeCard
        className="absolute left-[62%] top-[42%]"
        icon="person"
        title="关键人物 C"
        subtitle="角色"
        rows={[
          ["职位", "财务负责人"],
          ["关联度", "0.78"],
        ]}
      />
      <KnowledgeCard
        className="absolute left-[42%] top-[82%]"
        icon="corp"
        title="关联企业 D"
        subtitle="企业"
        rows={[
          ["注册资本", "2000万"],
          ["成立时间", "2020-03-21"],
        ]}
      />
      <KnowledgeCard
        className="absolute left-[14%] top-[82%]"
        icon="event"
        title="事件节点 X"
        subtitle="事件"
        rows={[
          ["时间", "2023-07-18"],
          ["影响度", "0.92"],
        ]}
      />

      {/* 右侧浮卡，收角放 */}
      <FloatingInsight
        className="absolute right-3 top-3 w-[180px]"
        title="推演路径 03"
        badge="高可推性"
      />
      <FloatingChart className="absolute right-3 bottom-3 w-[180px]" />
    </div>
  );
}
function EdgeLabel({
  x, y, text, width = 56,
}: {
  x: number;
  y: number;
  text: string;
  width?: number;
}) {
  return (
    <g>
      <rect
        x={x - width / 2}
        y={y - 9}
        width={width}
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
        "z-20 rounded-xl border border-slate-200 bg-white/85 p-2.5 shadow-[0_12px_30px_-12px_rgba(15,23,42,0.18)] backdrop-blur-md " +
        (className ?? "")
      }
    >
      <div className="flex items-center justify-between">
        <span className="text-[12px] font-semibold text-slate-900">{title}</span>
        <span className="rounded-md bg-[#FFF1F2] px-1.5 py-0.5 text-[10px] font-medium text-[#E5343F]">
          {badge}
        </span>
      </div>
      <div className="mt-1.5 flex items-center justify-between">
        <span className="text-[10.5px] text-slate-400">置信度</span>
        <span className="text-[14px] font-semibold text-slate-900">87%</span>
      </div>
      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div className="h-full w-[87%] rounded-full bg-gradient-to-r from-[#E5343F] to-[#A23BFF]" />
      </div>
      <div className="mt-2 text-[10.5px] font-medium text-slate-500">关键事件链</div>
      <ul className="mt-1 space-y-1">
        {[
          ["事件节点 X", "2023-07-18"],
          ["资金链事件", "2023-07-25"],
          ["关联企业介入", "2023-08-02"],
        ].map(([name, date]) => (
          <li key={name} className="flex items-center justify-between text-[10px]">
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
        "z-20 rounded-xl bg-[#0E1430]/[0.92] p-2.5 text-white shadow-[0_18px_40px_-16px_rgba(15,23,42,0.45)] backdrop-blur-md " +
        (className ?? "")
      }
    >
      <div className="flex items-center justify-between">
        <span className="text-[12px] font-semibold">推演洞察</span>
        <span className="inline-flex items-center gap-1 rounded-md bg-white/10 px-1.5 py-0.5 text-[10px] text-white/80">
          <Activity className="h-3 w-3" /> AI 分析中
        </span>
      </div>
      <svg viewBox="0 0 220 60" className="mt-1.5 h-[48px] w-full">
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
      <div className="mt-2 space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] text-white/75">关系演化趋势</span>
          <span className="inline-flex items-center rounded-md bg-[#2C5BFF]/25 px-2 py-0.5 text-[10px] font-medium text-[#8BA7FF]">
            增强
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-[11px] text-white/75">关联风险点</span>
          <span className="inline-flex h-5 min-w-[20px] items-center justify-center rounded-full bg-[#FF4B5C] px-1.5 text-[10.5px] font-semibold text-white">
            3
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-[11px] text-white/75">建议关注节点</span>
          <span className="inline-flex h-5 min-w-[20px] items-center justify-center rounded-full bg-[#2C5BFF] px-1.5 text-[10.5px] font-semibold text-white">
            7
          </span>
        </div>
      </div>
    </div>
  );
}
/* ─────────────────── Pipeline (bottom) ─────────────────── */

function Pipeline() {
  return (
    <section
      id="pipeline"
      className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-12"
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
