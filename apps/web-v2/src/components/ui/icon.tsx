import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

/**
 * Material Symbols Outlined 图标包装。
 *
 * 用法：
 *   <IconSymbol name="dashboard" />
 *   <IconSymbol name="play_arrow" filled className="text-primary" />
 *   <IconSymbol name="memory" size={20} weight={500} />
 */
export interface IconSymbolProps extends Omit<HTMLAttributes<HTMLSpanElement>, "children"> {
  /** Material Symbols 名称（snake_case） */
  name: string;
  /** 是否填充（FILL=1） */
  filled?: boolean;
  /** 字号（px） */
  size?: number;
  /** 字重 100-700，默认 400 */
  weight?: 100 | 200 | 300 | 400 | 500 | 600 | 700;
  /** GRAD 等级 -50 ~ 200，默认 0 */
  grade?: number;
  /** 光学尺寸 opsz 20-48，默认 24 */
  opticalSize?: number;
}

export function IconSymbol({
  name,
  filled = false,
  size,
  weight = 400,
  grade = 0,
  opticalSize = 24,
  className,
  style,
  ...props
}: IconSymbolProps) {
  return (
    <span
      aria-hidden
      className={cn("material-symbols-outlined", filled && "icon-fill", className)}
      style={{
        fontVariationSettings: `"FILL" ${filled ? 1 : 0}, "wght" ${weight}, "GRAD" ${grade}, "opsz" ${opticalSize}`,
        fontSize: size ? `${size}px` : undefined,
        ...style,
      }}
      {...props}
    >
      {name}
    </span>
  );
}
