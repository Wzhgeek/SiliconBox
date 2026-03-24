"use client";

import { useEffect, useState } from "react";
import { Users } from "lucide-react";
import { api, type AgentItem } from "@/lib/api";

/** 角色类型中文映射 */
const ROLE_LABEL: Record<string, string> = {
  investigator: "调查者", witness: "证人", suspect: "嫌疑人",
  official: "官方", opinion_leader: "意见领袖", spreader: "传播者",
};

const ROLE_COLOR: Record<string, string> = {
  investigator: "bg-blue-500/20 text-blue-300",
  witness: "bg-amber-500/20 text-amber-300",
  suspect: "bg-red-500/20 text-red-300",
  official: "bg-emerald-500/20 text-emerald-300",
  opinion_leader: "bg-purple-500/20 text-purple-300",
  spreader: "bg-cyan-500/20 text-cyan-300",
};

interface Props {
  projectId: string;
}

export default function AgentsView({ projectId }: Props) {
  const [agents, setAgents] = useState<AgentItem[]>([]);

  useEffect(() => {
    api.listAgents(projectId).then(setAgents).catch(console.error);
  }, [projectId]);

  return (
    <div>
      <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
        <Users className="w-5 h-5 text-[var(--accent)]" />
        角色列表（{agents.length}）
      </h2>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {agents.map((agent) => (
          <div key={agent.id} className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4">
            <div className="flex items-center gap-2 mb-3">
              <span className={`text-xs px-2 py-0.5 rounded-full ${ROLE_COLOR[agent.role_type] || "bg-gray-500/20 text-gray-300"}`}>
                {ROLE_LABEL[agent.role_type] || agent.role_type}
              </span>
              <span className="text-sm font-medium">
                {(agent.persona_json as Record<string, string>).entity_name || "未知"}
              </span>
            </div>
            <div className="space-y-2 text-xs text-[var(--text-muted)]">
              <div>
                <span className="text-[var(--text-muted)]">目标：</span>
                {agent.goals_json.join("、") || "无"}
              </div>
              <div>
                <span className="text-[var(--text-muted)]">特质：</span>
                {agent.traits_json.join("、") || "无"}
              </div>
              <div>
                <span className="text-[var(--text-muted)]">信念：</span>
                {agent.beliefs_json.join("、") || "无"}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
