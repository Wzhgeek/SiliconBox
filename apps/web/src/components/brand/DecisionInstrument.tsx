import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

function Stage({
  index,
  zh,
  en,
  last = false,
  children,
}: {
  index: string;
  zh: string;
  en: string;
  last?: boolean;
  children: ReactNode;
}) {
  return (
    <li className="relative grid grid-cols-[28px_minmax(0,1fr)] gap-x-3.5 sm:gap-x-4">
      <div className="flex flex-col items-center">
        <span className="flex h-7 w-7 shrink-0 items-center justify-center border border-border bg-secondary/60 font-mono text-[10px] font-medium tabular-nums text-muted-foreground">
          {index}
        </span>
        {!last && (
          <span aria-hidden="true" className="mt-1 w-px flex-1 bg-border" />
        )}
      </div>
      <div className={cn("min-w-0", !last && "pb-5")}>
        <div className="flex h-7 flex-wrap items-baseline gap-x-2">
          <p className="font-serif text-[16px] font-semibold leading-none tracking-[-0.005em] text-foreground">
            {zh}
          </p>
          <span className="font-mono text-[9.5px] uppercase tracking-[0.2em] text-muted-foreground">
            {en}
          </span>
        </div>
        <div className="mt-2.5">{children}</div>
      </div>
    </li>
  );
}

/**
 * Schematic product visual: evidence → scenario → branches → report.
 * Everything is HTML/CSS/SVG; it labels itself as a schematic and shows
 * the trust boundary (uncited model estimates are named as such).
 */
export function DecisionInstrument({ className }: { className?: string }) {
  return (
    <figure className={cn("relative mx-auto w-full max-w-[600px]", className)}>
      <div
        aria-hidden="true"
        className="absolute -bottom-3.5 -right-3.5 -z-10 hidden h-full w-full border border-border sm:block"
      />
      <div className="relative overflow-hidden rounded-md border border-border bg-card shadow-instrument">
        <div className="flex items-center justify-between gap-3 border-b border-border bg-secondary/40 px-4 py-2.5 sm:px-5">
          <span className="flex items-center gap-2 font-mono text-[9.5px] uppercase tracking-[0.2em] text-muted-foreground">
            <span
              aria-hidden="true"
              className="h-1.5 w-1.5 rounded-full bg-brand"
            />
            Decision record
          </span>
          <span className="font-mono text-[9.5px] uppercase tracking-[0.18em] text-muted-foreground">
            示意 · Schematic
          </span>
        </div>

        <div className="px-4 py-5 sm:px-6 sm:py-6">
          <p className="editorial-kicker">From evidence to decision</p>
          <p className="mt-1.5 font-serif text-[21px] leading-snug tracking-[-0.01em] sm:text-[23px]">
            一条可以回看的推演链
          </p>

          <ol className="mt-5">
            <Stage index="01" zh="证据" en="Evidence">
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded-[3px] border border-border bg-background/70 px-3 py-2.5">
                  <div className="flex items-center justify-between gap-2 font-mono text-[8.5px] uppercase tracking-[0.14em] text-muted-foreground">
                    <span>原始材料</span>
                    <span className="text-brand">p. 12</span>
                  </div>
                  <div className="mt-2.5 space-y-1.5" aria-hidden="true">
                    <div className="h-[3px] w-full bg-muted-foreground/25" />
                    <div className="h-[3px] w-11/12 bg-muted-foreground/20" />
                    <div className="h-[3px] w-3/4 bg-brand/55" />
                    <div className="h-[3px] w-5/6 bg-muted-foreground/20" />
                  </div>
                </div>
                <div className="rounded-[3px] border border-border bg-background/70 px-3 py-2">
                  <div className="flex items-center justify-between gap-2 font-mono text-[8.5px] uppercase tracking-[0.14em] text-muted-foreground">
                    <span>图谱关系</span>
                    <span>graph</span>
                  </div>
                  <svg
                    viewBox="0 0 132 46"
                    className="mt-1.5 h-11 w-full text-muted-foreground"
                    role="img"
                    aria-label="图谱关系示意：材料、角色与事件彼此连接"
                  >
                    <g
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1"
                      opacity="0.55"
                    >
                      <path d="M20 30 48 12M48 12l30 14M78 26l30-14M108 12l14 20M78 26l-8 12M70 38l40-12" />
                    </g>
                    <circle
                      cx="20"
                      cy="30"
                      r="3.5"
                      fill="hsl(var(--card))"
                      stroke="currentColor"
                      strokeWidth="1.2"
                    />
                    <circle
                      cx="48"
                      cy="12"
                      r="3.5"
                      fill="hsl(var(--card))"
                      stroke="currentColor"
                      strokeWidth="1.2"
                    />
                    <circle cx="78" cy="26" r="5" className="fill-brand" />
                    <circle
                      cx="108"
                      cy="12"
                      r="3.5"
                      fill="hsl(var(--card))"
                      stroke="currentColor"
                      strokeWidth="1.2"
                    />
                    <circle
                      cx="122"
                      cy="32"
                      r="3.5"
                      fill="hsl(var(--card))"
                      stroke="currentColor"
                      strokeWidth="1.2"
                    />
                    <circle
                      cx="70"
                      cy="38"
                      r="3"
                      fill="hsl(var(--card))"
                      stroke="currentColor"
                      strokeWidth="1.2"
                    />
                  </svg>
                </div>
              </div>
            </Stage>

            <Stage index="02" zh="情境" en="Scenario">
              <div className="flex flex-wrap items-center gap-x-1.5 gap-y-2">
                {["角色", "互动规则", "时间线快照"].map((label, i) => (
                  <span key={label} className="flex items-center gap-1.5">
                    {i > 0 && (
                      <span
                        aria-hidden="true"
                        className="h-px w-3 bg-border"
                      />
                    )}
                    <span className="inline-flex items-center gap-1.5 rounded-[3px] border border-border bg-background/70 px-2.5 py-1 text-[11.5px] leading-5 text-foreground/90">
                      <span
                        aria-hidden="true"
                        className="h-1 w-1 shrink-0 bg-brand"
                      />
                      {label}
                    </span>
                  </span>
                ))}
              </div>
            </Stage>

            <Stage index="03" zh="分支" en="Branches">
              <div className="flex items-center gap-3">
                <svg
                  viewBox="0 0 60 100"
                  className="h-[92px] w-[50px] shrink-0 overflow-visible"
                  aria-hidden="true"
                >
                  <g
                    fill="none"
                    strokeWidth="1.25"
                    strokeLinecap="round"
                  >
                    <path
                      d="M2 50 C 22 50, 26 16, 54 16"
                      stroke="hsl(var(--border))"
                    />
                    <path
                      d="M2 50 C 24 50, 26 50, 54 50"
                      stroke="hsl(var(--brand))"
                      strokeWidth="1.6"
                    />
                    <path
                      d="M2 50 C 22 50, 26 84, 54 84"
                      stroke="hsl(var(--border))"
                    />
                  </g>
                  <circle cx="2" cy="50" r="2.5" className="fill-brand" />
                  <circle
                    cx="56"
                    cy="16"
                    r="3"
                    fill="hsl(var(--card))"
                    stroke="hsl(var(--border))"
                    strokeWidth="1.25"
                  />
                  <circle cx="56" cy="50" r="3.2" className="fill-brand" />
                  <circle
                    cx="56"
                    cy="84"
                    r="3"
                    fill="hsl(var(--card))"
                    stroke="hsl(var(--border))"
                    strokeWidth="1.25"
                  />
                </svg>
                <ul className="min-w-0 flex-1 space-y-1.5">
                  <li className="flex min-h-8 flex-wrap items-center justify-between gap-x-2 gap-y-0.5 rounded-[3px] border border-transparent px-2.5 py-1 text-[12px] leading-5 text-muted-foreground">
                    <span className="font-medium text-foreground/80">
                      分支 A
                    </span>
                    <span className="text-[10.5px]">模型估计 · 未附引用</span>
                  </li>
                  <li className="flex min-h-8 flex-wrap items-center justify-between gap-x-2 gap-y-0.5 rounded-[3px] border border-brand/25 bg-brand-soft/70 px-2.5 py-1 text-[12px] leading-5">
                    <span className="font-medium">分支 B</span>
                    <span className="text-[10.5px] text-brand">
                      模型估计 · 引用时间线 [1]
                    </span>
                  </li>
                  <li className="flex min-h-8 flex-wrap items-center justify-between gap-x-2 gap-y-0.5 rounded-[3px] border border-transparent px-2.5 py-1 text-[12px] leading-5 text-muted-foreground">
                    <span className="font-medium text-foreground/80">
                      分支 C
                    </span>
                    <span className="text-[10.5px]">模型估计 · 未附引用</span>
                  </li>
                </ul>
              </div>
            </Stage>

            <Stage index="04" zh="报告" en="Report" last>
              <div className="rounded-[3px] border border-border bg-background/70">
                <div className="flex items-center justify-between gap-2 border-b border-border px-3 py-2 font-mono text-[8.5px] uppercase tracking-[0.14em] text-muted-foreground">
                  <span>Situation report</span>
                  <span className="text-brand">引用可回链</span>
                </div>
                <div className="px-3 py-2.5">
                  <div className="flex items-baseline justify-between gap-3 font-mono text-[8.5px] uppercase tracking-[0.14em] text-muted-foreground">
                    <span>报告段落</span>
                    <span>Citation index</span>
                  </div>
                  <p className="mt-1.5 text-[12.5px] leading-relaxed text-foreground/85">
                    若回应延后一天，讨论焦点可能从「发生了什么」转向「为何迟」。
                    <sup className="mx-0.5 font-mono text-[9px] text-brand">
                      [1]
                    </sup>
                    <span className="text-muted-foreground">
                      这是情境中的模型推演，不是事实陈述。
                    </span>
                  </p>
                  <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                    <span className="inline-flex items-center gap-1.5 rounded-[3px] border border-border bg-card px-2 py-0.5 font-mono text-[9px] text-muted-foreground">
                      <span className="text-brand">[1]</span> 时间线事件
                    </span>
                    <span className="inline-flex items-center gap-1.5 rounded-[3px] border border-border bg-card px-2 py-0.5 font-mono text-[9px] text-muted-foreground">
                      <span className="text-brand">[2]</span> 角色发言
                    </span>
                    <span className="inline-flex items-center gap-1.5 rounded-[3px] border border-dashed border-border px-2 py-0.5 font-mono text-[9px] text-muted-foreground">
                      缺口 · 未定位引用
                    </span>
                  </div>
                </div>
              </div>
            </Stage>
          </ol>
        </div>
      </div>

      <figcaption className="mt-3 flex max-w-[600px] items-start gap-2.5 px-1 text-[11.5px] leading-relaxed text-muted-foreground">
        <span
          aria-hidden="true"
          className="mt-[7px] h-1 w-1 shrink-0 bg-brand"
        />
        <span>
          示意图。分支是情境中的模型估计，不是概率承诺，也不是对未来的预测；没有事件引用的分支会被如实标出。
        </span>
      </figcaption>
    </figure>
  );
}
