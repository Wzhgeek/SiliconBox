import { cn } from "@/lib/utils";

function NodeCard({
  code,
  name,
  value,
  unit,
  detail,
  warn = false,
  selected = false,
}: {
  code: string;
  name: string;
  value: string;
  unit: string;
  detail?: string;
  warn?: boolean;
  selected?: boolean;
}) {
  return (
    <div
      className={cn(
        "min-w-0 rounded-md border px-3 py-3 backdrop-blur-sm",
        selected
          ? "border-[#7FA4FF] bg-[#2255DF]/25"
          : warn
            ? "border-[#F0A06A]/70 bg-[#A5460D]/15"
            : "border-white/15 bg-white/[0.055]",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-[#A9C3EA]">
          {code}
        </span>
        {selected && (
          <span className="rounded-sm bg-[#3E70E4] px-1.5 py-0.5 text-[10px] font-medium leading-none text-white">
            推荐
          </span>
        )}
        {warn && (
          <span className="inline-flex items-center gap-1 rounded-sm bg-[#A5460D] px-1.5 py-0.5 text-[10px] font-medium leading-none text-white">
            <svg viewBox="0 0 12 12" className="h-2.5 w-2.5" aria-hidden="true">
              <path d="M6 1.2 11 10.4H1Z" fill="currentColor" />
              <path d="M6 4.4v3.1" stroke="#A5460D" strokeWidth="1.2" />
              <circle cx="6" cy="8.8" r="0.6" fill="#A5460D" />
            </svg>
            缺口
          </span>
        )}
      </div>
      <p className="mt-1.5 text-[12.5px] leading-tight text-[#DCE8FA]">{name}</p>
      <p className="mt-2 flex flex-wrap items-baseline gap-x-1.5">
        <span className="bp-num text-[26px] font-semibold leading-none text-white sm:text-[28px]">
          {value}
        </span>
        <span className="text-[11px] text-[#A9C3EA]">{unit}</span>
      </p>
      {detail && (
        <p
          className={cn(
            "mt-1.5 text-[11px] leading-snug",
            warn ? "text-[#FFC08C]" : "text-[#A9C3EA]",
          )}
        >
          {detail}
        </p>
      )}
    </div>
  );
}

function Link({
  label,
  tone = "default",
}: {
  label: string;
  tone?: "default" | "warn";
}) {
  return (
    <div className="flex items-center justify-center gap-2 py-1 sm:flex-col sm:py-0">
      <span
        aria-hidden="true"
        className={cn(
          "h-5 w-px shrink-0 border-l sm:h-px sm:w-full sm:border-l-0",
          tone === "warn"
            ? "border-dashed border-[#F0A06A]/80"
            : "border-[#8FB4FF]/45",
        )}
      />
      <span className="whitespace-nowrap font-mono text-[9.5px] leading-none tracking-[0.04em] text-[#A9C3EA]">
        {label}
      </span>
      <span
        aria-hidden="true"
        className={cn(
          "h-5 w-px shrink-0 border-l sm:h-px sm:w-full sm:border-l-0",
          tone === "warn"
            ? "border-dashed border-[#F0A06A]/80"
            : "border-[#8FB4FF]/45",
        )}
      />
    </div>
  );
}

/**
 * Landing-page link diagram: a delivery chain on a deep-blue drafting canvas,
 * answering "which order is hit when supply slips?" with the same numbers the
 * workbench shows. Pure HTML/CSS, responsive from 320px upward.
 */
export function DecisionInstrument({ className }: { className?: string }) {
  return (
    <figure className={cn("relative mx-auto w-full max-w-[880px]", className)}>
      <div className="bp-canvas overflow-hidden border border-white/10">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 px-4 py-3 sm:px-5">
          <div className="flex min-w-0 items-center gap-2">
            <span
              aria-hidden="true"
              className="h-2 w-2 shrink-0 rounded-[2px] bg-[#7FA4FF]"
            />
            <span className="font-mono text-[10.5px] uppercase tracking-[0.18em] text-[#A9C3EA]">
              HB-01 · 交付链路
            </span>
          </div>
          <span className="rounded-full border border-white/15 px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.12em] text-[#DCE8FA]">
            方案 C · 本地调拨
          </span>
        </div>

        <div className="px-4 pb-5 pt-4 sm:px-5">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <p className="text-[16px] font-semibold leading-snug text-white sm:text-[18px]">
              车载显示模组缺料保交付
            </p>
            <p className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#A9C3EA]">
              需求 1,200 套 · D3 18:00 交付
            </p>
          </div>

          <div
            role="img"
            aria-label="交付链路：黄石驱动板可用 780 片，经增补 180 片进入武汉模组厂，形成 1,140 套可交付；其中襄阳整车厂 800 / 800 套足量交付，十堰装配厂 340 / 400 套，缺 60 套，尚未满足交付约束。"
            className="mt-4 grid grid-cols-1 items-stretch gap-1 sm:grid-cols-[1fr_56px_1fr_56px_1.1fr] sm:gap-0"
          >
            <NodeCard
              code="上游 · 黄石"
              name="驱动板"
              value="780"
              unit="片 可用总量"
              detail="增补 180 片已计入"
            />
            <Link label="×1 套/片" />
            <NodeCard
              code="加工 · 武汉"
              name="模组厂"
              value="1,140"
              unit="套 可交付"
              detail="含成品 360 套"
              selected
            />
            <Link label="按单分配" tone="warn" />
            <div className="grid grid-cols-1 gap-2">
              <NodeCard
                code="下游 · 襄阳"
                name="整车厂"
                value="800"
                unit="/ 800 套"
                detail="足量交付"
              />
              <NodeCard
                code="下游 · 十堰"
                name="装配厂"
                value="340"
                unit="/ 400 套"
                detail="缺 60 套 · 待协商分批窗口"
                warn
              />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-white/10 pt-3 text-[11.5px] text-[#A9C3EA]">
            <span>
              可交付{" "}
              <b className="bp-num ml-1 text-[13px] font-semibold text-white">
                1,140 套
              </b>
            </span>
            <span className="inline-flex items-center gap-1">
              <svg viewBox="0 0 12 12" className="h-3 w-3 text-[#FFC08C]" aria-hidden="true">
                <path d="M6 1.2 11 10.4H1Z" fill="currentColor" />
              </svg>
              未满足约束{" "}
              <b className="bp-num ml-1 text-[13px] font-semibold text-[#FFC08C]">
                缺口 60 套
              </b>
            </span>
            <span>
              增量费用{" "}
              <b className="bp-num ml-1 text-[13px] font-semibold text-white">
                ¥9,000
              </b>
            </span>
            <span className="ml-auto hidden font-mono text-[10px] uppercase tracking-[0.14em] text-[#8FB4FF] lg:inline">
              点节点 · 回看证据
            </span>
          </div>
        </div>
      </div>

      <figcaption className="mt-3 flex items-start gap-2.5 px-1 text-[11.5px] leading-relaxed text-muted-foreground">
        <span
          aria-hidden="true"
          className="mt-[7px] h-1 w-1 shrink-0 rounded-[1px] bg-primary"
        />
        <span>
          同一输入快照下的 A / B / C 方案比较：每个数字都能追溯到材料、规则与计算过程。
        </span>
      </figcaption>
    </figure>
  );
}
