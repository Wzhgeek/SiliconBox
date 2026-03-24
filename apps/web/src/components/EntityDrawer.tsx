"use client";

import { X } from "lucide-react";
import type { EntityItem } from "@/lib/api";

/** 实体类型中文标签 */
const TYPE_LABEL: Record<string, string> = {
  person: "人物", org: "组织", place: "地点",
  event: "事件", evidence: "证据", resource: "资源",
};

const TYPE_COLOR: Record<string, string> = {
  person: "bg-indigo-500/20 text-indigo-300",
  org: "bg-green-500/20 text-green-300",
  place: "bg-amber-500/20 text-amber-300",
  event: "bg-red-500/20 text-red-300",
  evidence: "bg-purple-500/20 text-purple-300",
  resource: "bg-cyan-500/20 text-cyan-300",
};

interface Props {
  entity: EntityItem | null;
  onClose: () => void;
}

export default function EntityDrawer({ entity, onClose }: Props) {
  if (!entity) return null;

  return (
    <div className="fixed inset-y-0 right-0 w-96 bg-[var(--bg-card)] border-l border-[var(--border)] shadow-2xl z-50 flex flex-col">
      {/* 头部 */}
      <div className="flex items-center justify-between px-5 py-4 border-b border-[var(--border)]">
        <div className="flex items-center gap-2">
          <span className={`text-xs px-2 py-0.5 rounded-full ${TYPE_COLOR[entity.entity_type] || "bg-gray-500/20 text-gray-300"}`}>
            {TYPE_LABEL[entity.entity_type] || entity.entity_type}
          </span>
          <h3 className="text-base font-semibold">{entity.name}</h3>
        </div>
        <button onClick={onClose} className="p-1 rounded hover:bg-[var(--bg-hover)] transition-colors">
          <X className="w-4 h-4 text-[var(--text-muted)]" />
        </button>
      </div>

      {/* 内容 */}
      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {/* 编码 */}
        <div>
          <div className="text-xs text-[var(--text-muted)] mb-1">编码</div>
          <div className="text-sm font-mono">{entity.entity_code}</div>
        </div>

        {/* 摘要 */}
        {entity.summary && (
          <div>
            <div className="text-xs text-[var(--text-muted)] mb-1">摘要</div>
            <div className="text-sm leading-relaxed">{entity.summary}</div>
          </div>
        )}

        {/* 置信度 */}
        {entity.confidence_score != null && (
          <div>
            <div className="text-xs text-[var(--text-muted)] mb-1">置信度</div>
            <div className="flex items-center gap-2">
              <div className="flex-1 h-2 rounded-full bg-[var(--bg-hover)]">
                <div
                  className="h-full rounded-full bg-[var(--accent)]"
                  style={{ width: `${entity.confidence_score * 100}%` }}
                />
              </div>
              <span className="text-xs text-[var(--text-muted)]">
                {(entity.confidence_score * 100).toFixed(0)}%
              </span>
            </div>
          </div>
        )}

        {/* 属性 */}
        {Object.keys(entity.attrs_json).length > 0 && (
          <div>
            <div className="text-xs text-[var(--text-muted)] mb-2">属性</div>
            <div className="space-y-1.5">
              {Object.entries(entity.attrs_json).map(([key, value]) => (
                <div key={key} className="flex items-start gap-2 text-sm">
                  <span className="text-[var(--text-muted)] shrink-0">{key}：</span>
                  <span className="break-all">{String(value)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
