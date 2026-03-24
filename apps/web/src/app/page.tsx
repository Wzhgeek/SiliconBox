"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Search, Shield, Globe, ArrowRight, Loader2 } from "lucide-react";
import { api } from "@/lib/api";

/** 场景卡片配置 */
const SCENARIOS = [
  {
    key: "case_reasoning",
    title: "案件推理沙盘",
    subtitle: "Demo A",
    icon: Search,
    description: "导入案件材料，自动构建关系图谱，模拟调查过程，输出最可能事件链和关键证据冲突点。",
    demo_code: "case_demo_001",
    color: "from-indigo-500/20 to-purple-500/20",
    border: "border-indigo-500/30",
    iconColor: "text-indigo-400",
  },
  {
    key: "social_opinion",
    title: "社会舆情推演",
    subtitle: "Demo B",
    icon: Globe,
    description: "导入新闻或政策材料，模拟信息传播和立场变化，输出舆情走向和干预建议。",
    demo_code: "social_demo_001",
    color: "from-emerald-500/20 to-teal-500/20",
    border: "border-emerald-500/30",
    iconColor: "text-emerald-400",
  },
] as const;

export default function HomePage() {
  const router = useRouter();
  const [loading, setLoading] = useState<string | null>(null);

  /** 一键创建项目并跳转 */
  const handleStart = async (scenario: (typeof SCENARIOS)[number]) => {
    setLoading(scenario.key);
    try {
      const project = await api.createProject({
        name: scenario.title,
        scenario_type: scenario.key,
        description: scenario.description,
        demo_dataset_code: scenario.demo_code,
      });
      router.push(`/projects/${project.id}`);
    } catch (err) {
      console.error("创建项目失败:", err);
      alert("创建项目失败，请确认后端服务已启动。");
    } finally {
      setLoading(null);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      {/* 顶部导航 */}
      <header className="border-b border-[var(--border)] px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Shield className="w-7 h-7 text-[var(--accent)]" />
          <span className="text-lg font-semibold tracking-wide">Silicon Sandbox</span>
        </div>
        <a
          href="/projects"
          className="text-sm text-[var(--text-muted)] hover:text-[var(--accent)] transition-colors"
        >
          查看已有项目 →
        </a>
      </header>

      {/* 主内容 */}
      <main className="flex-1 flex flex-col items-center justify-center px-6 py-16">
        <h1 className="text-4xl font-bold mb-3 text-center">
          复杂事件，<span className="text-[var(--accent)]">可推演</span>
        </h1>
        <p className="text-[var(--text-muted)] text-lg mb-12 text-center max-w-xl">
          导入材料，自动构建世界图谱，运行多角色模拟，输出因果链和分支未来。
        </p>

        {/* 场景卡片 */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 w-full max-w-3xl">
          {SCENARIOS.map((s) => {
            const Icon = s.icon;
            const isLoading = loading === s.key;
            return (
              <button
                key={s.key}
                onClick={() => handleStart(s)}
                disabled={!!loading}
                className={`
                  group relative text-left rounded-xl border ${s.border}
                  bg-gradient-to-br ${s.color} p-6
                  hover:scale-[1.02] transition-all duration-200
                  disabled:opacity-60 disabled:cursor-not-allowed
                `}
              >
                <div className="flex items-center gap-3 mb-3">
                  <Icon className={`w-6 h-6 ${s.iconColor}`} />
                  <span className="text-xs text-[var(--text-muted)] uppercase tracking-wider">
                    {s.subtitle}
                  </span>
                </div>
                <h2 className="text-xl font-semibold mb-2">{s.title}</h2>
                <p className="text-sm text-[var(--text-muted)] mb-4 leading-relaxed">
                  {s.description}
                </p>
                <div className="flex items-center gap-2 text-sm text-[var(--accent)]">
                  {isLoading ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
                  )}
                  <span>{isLoading ? "创建中..." : "开始体验"}</span>
                </div>
              </button>
            );
          })}
        </div>
      </main>

      {/* 底部 */}
      <footer className="border-t border-[var(--border)] px-6 py-4 text-center text-xs text-[var(--text-muted)]">
        Silicon Sandbox v0.1 · 智能沙盘模拟平台
      </footer>
    </div>
  );
}
