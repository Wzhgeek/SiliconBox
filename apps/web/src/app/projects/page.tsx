"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Shield, Search, Globe, FolderOpen, Plus, Loader2, ChevronRight } from "lucide-react";
import { api, type Project } from "@/lib/api";

/** 场景类型配置 */
const SCENARIO_META: Record<string, { label: string; icon: typeof Search; color: string }> = {
  case_reasoning: { label: "案件推理", icon: Search, color: "text-indigo-400" },
  social_opinion: { label: "舆情推演", icon: Globe, color: "text-emerald-400" },
};

export default function ProjectsPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listProjects()
      .then(setProjects)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      {/* 顶部导航 */}
      <header className="border-b border-[var(--border)] px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <a href="/" className="flex items-center gap-2 hover:opacity-80">
            <Shield className="w-6 h-6 text-[var(--accent)]" />
            <span className="text-lg font-semibold">Silicon Sandbox</span>
          </a>
          <ChevronRight className="w-4 h-4 text-[var(--text-muted)]" />
          <span className="text-sm text-[var(--text-muted)]">项目列表</span>
        </div>
        <button
          onClick={() => router.push("/")}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-[var(--accent)] text-white text-sm hover:bg-[var(--accent-hover)] transition-colors"
        >
          <Plus className="w-4 h-4" />
          新建项目
        </button>
      </header>

      {/* 内容 */}
      <main className="flex-1 p-6 max-w-5xl mx-auto w-full">
        {loading ? (
          <div className="flex items-center justify-center h-64">
            <Loader2 className="w-8 h-8 animate-spin text-[var(--accent)]" />
          </div>
        ) : projects.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-64 text-[var(--text-muted)]">
            <FolderOpen className="w-16 h-16 mb-4 opacity-20" />
            <p className="mb-4">暂无项目，从首页创建一个吧</p>
            <button
              onClick={() => router.push("/")}
              className="px-4 py-2 rounded-lg bg-[var(--accent)] text-white text-sm"
            >
              去创建
            </button>
          </div>
        ) : (
          <div className="space-y-3">
            {projects.map((p) => {
              const meta = SCENARIO_META[p.scenario_type];
              const Icon = meta?.icon || FolderOpen;
              return (
                <button
                  key={p.id}
                  onClick={() => router.push(`/projects/${p.id}`)}
                  className="w-full text-left rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-5 hover:border-[var(--accent)]/30 transition-colors group"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <Icon className={`w-5 h-5 ${meta?.color || "text-[var(--text-muted)]"}`} />
                      <div>
                        <div className="font-medium group-hover:text-[var(--accent)] transition-colors">
                          {p.name}
                        </div>
                        <div className="text-xs text-[var(--text-muted)] mt-0.5">
                          {meta?.label || p.scenario_type} · {new Date(p.created_at).toLocaleDateString("zh-CN")}
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className={`text-xs px-2 py-0.5 rounded ${
                        p.status === "active" ? "bg-green-500/20 text-green-300" : "bg-gray-500/20 text-gray-300"
                      }`}>
                        {p.status === "active" ? "进行中" : p.status}
                      </span>
                      <ChevronRight className="w-4 h-4 text-[var(--text-muted)] group-hover:text-[var(--accent)]" />
                    </div>
                  </div>
                  {p.description && (
                    <p className="text-xs text-[var(--text-muted)] mt-2 line-clamp-2">{p.description}</p>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}
