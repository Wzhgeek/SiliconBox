"use client";

import { useEffect, useState, useRef } from "react";
import {
  FileText, Upload, Download, Eye, Loader2, AlertCircle, Plus, Trash2,
} from "lucide-react";
import { api, type DocumentItem } from "@/lib/api";

interface Props {
  projectId: string;
}

export default function DocumentManager({ projectId }: Props) {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null);
  const [uploading, setUploading] = useState(false);
  const [previewContent, setPreviewContent] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  /** 加载文档列表 */
  const loadDocuments = async () => {
    setLoading(true);
    try {
      const docs = await api.listDocuments(projectId);
      setDocuments(docs);
    } catch (err) {
      console.error("加载文档失败:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadDocuments(); }, [projectId]);

  /** 上传文档 */
  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      await api.uploadDocument(projectId, file);
      await loadDocuments();
    } catch (err) {
      console.error("上传失败:", err);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  /** 选中文档并加载预览 */
  const handleSelectDoc = async (doc: DocumentItem) => {
    setSelectedDoc(doc);
    setPreviewContent(null);
    // 文本类文档直接显示 content_text
    if (doc.content_text) {
      setPreviewContent(doc.content_text);
      return;
    }
    // 尝试加载预览
    setPreviewLoading(true);
    try {
      const url = api.getDocumentPreviewUrl(projectId, doc.id);
      const res = await fetch(url);
      if (res.ok) {
        const text = await res.text();
        setPreviewContent(text);
      }
    } catch {
      setPreviewContent("预览加载失败");
    } finally {
      setPreviewLoading(false);
    }
  };

  /** 下载文档 */
  const handleDownload = (doc: DocumentItem) => {
    const url = api.getDocumentDownloadUrl(projectId, doc.id);
    window.open(url, "_blank");
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-[var(--accent)]" />
      </div>
    );
  }

  return (
    <div className="flex gap-4 h-full">
      {/* 左侧：文档列表 */}
      <div className="w-72 flex-shrink-0 flex flex-col">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <FileText className="w-4 h-4 text-[var(--accent)]" />
            文档（{documents.length}）
          </h3>
          <label className={`cursor-pointer px-2 py-1 rounded text-xs flex items-center gap-1
            bg-[var(--accent)]/15 text-[var(--accent)] hover:bg-[var(--accent)]/25 transition-colors
            ${uploading ? "opacity-50 pointer-events-none" : ""}`}>
            {uploading ? <Loader2 className="w-3 h-3 animate-spin" /> : <Upload className="w-3 h-3" />}
            上传
            <input ref={fileInputRef} type="file" className="hidden" onChange={handleUpload} disabled={uploading} />
          </label>
        </div>

        <div className="space-y-1 overflow-y-auto flex-1">
          {documents.length === 0 ? (
            <p className="text-xs text-[var(--text-muted)] text-center py-8">暂无文档</p>
          ) : (
            documents.map((doc) => (
              <button
                key={doc.id}
                onClick={() => handleSelectDoc(doc)}
                className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors flex items-center gap-2 ${
                  selectedDoc?.id === doc.id
                    ? "bg-[var(--accent)]/15 text-[var(--accent)]"
                    : "hover:bg-[var(--bg-hover)] text-[var(--text)]"
                }`}
              >
                <FileText className="w-3.5 h-3.5 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <div className="truncate">{doc.name}</div>
                  <div className="text-xs text-[var(--text-muted)]">{doc.file_type} · {doc.parse_status}</div>
                </div>
              </button>
            ))
          )}
        </div>
      </div>

      {/* 右侧：文档详情/预览 */}
      <div className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--bg-card)] p-4 overflow-auto">
        {!selectedDoc ? (
          <div className="h-full flex items-center justify-center text-[var(--text-muted)]">
            <div className="text-center">
              <FileText className="w-12 h-12 mx-auto mb-3 opacity-20" />
              <p className="text-sm">选择文档查看详情</p>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {/* 文档元信息 */}
            <div className="flex items-center justify-between">
              <h3 className="font-semibold">{selectedDoc.name}</h3>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleDownload(selectedDoc)}
                  className="px-2 py-1 rounded text-xs flex items-center gap-1 bg-blue-500/15 text-blue-400 hover:bg-blue-500/25"
                >
                  <Download className="w-3 h-3" /> 下载
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 text-sm">
              <div><span className="text-[var(--text-muted)]">类型：</span>{selectedDoc.file_type}</div>
              <div><span className="text-[var(--text-muted)]">来源：</span>{selectedDoc.source_type}</div>
              <div><span className="text-[var(--text-muted)]">状态：</span>{selectedDoc.parse_status}</div>
              <div><span className="text-[var(--text-muted)]">创建：</span>{new Date(selectedDoc.created_at).toLocaleString()}</div>
            </div>

            {/* 预览区域 */}
            <div className="border-t border-[var(--border)] pt-4">
              <h4 className="text-sm font-semibold mb-2 flex items-center gap-1">
                <Eye className="w-4 h-4" /> 内容预览
              </h4>
              {previewLoading ? (
                <div className="flex items-center gap-2 text-sm text-[var(--text-muted)]">
                  <Loader2 className="w-4 h-4 animate-spin" /> 加载中...
                </div>
              ) : previewContent ? (
                <pre className="text-xs text-[var(--text-muted)] whitespace-pre-wrap overflow-auto max-h-96 bg-[var(--bg)] rounded p-3">
                  {previewContent}
                </pre>
              ) : (
                <p className="text-sm text-[var(--text-muted)]">无可预览内容</p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
