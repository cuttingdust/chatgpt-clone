"use client";

import { useEffect, useState } from "react";
import { Layers, Loader2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { listDocumentChunks } from "@/lib/document-upload";
import type { Document, DocumentChunk } from "@/types/knowledge";
import { cn } from "@/lib/utils";

interface ChunkPreviewPanelProps {
  open: boolean;
  document: Document | null;
  kbId: string;
  token: string;
  onClose: () => void;
}

export function ChunkPreviewPanel({
  open,
  document,
  kbId,
  token,
  onClose,
}: ChunkPreviewPanelProps) {
  const [chunks, setChunks] = useState<DocumentChunk[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !document) return;
    setLoading(true);
    setError(null);
    setChunks([]);
    setExpandedId(null);
    void listDocumentChunks(token, kbId, document.id)
      .then(setChunks)
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false));
  }, [open, document, kbId, token]);

  if (!open || !document) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="chunk-preview-title"
      data-testid="chunk-preview-panel"
      onClick={onClose}
    >
      <div
        className={cn(
          "flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-lg border shadow-2xl",
          "bg-card text-card-foreground",
        )}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex shrink-0 items-start justify-between gap-3 border-b px-4 py-3">
          <div className="min-w-0">
            <h2
              id="chunk-preview-title"
              className="flex items-center gap-2 text-sm font-semibold"
            >
              <Layers className="h-4 w-4" />
              切片预览
            </h2>
            <p className="mt-1 truncate text-xs text-muted-foreground">
              {document.filename} · {document.chunk_count} 切片
            </p>
          </div>
          <Button type="button" variant="ghost" size="icon" onClick={onClose}>
            <X className="h-4 w-4" />
          </Button>
        </div>

        <div className="min-h-0 flex-1 overflow-auto bg-background p-4">
          {loading && (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              加载切片…
            </div>
          )}
          {error && (
            <p className="text-sm text-red-600 dark:text-red-400" role="alert">
              {error}
            </p>
          )}
          {!loading && !error && chunks.length === 0 && (
            <p className="text-sm text-muted-foreground" data-testid="chunk-list-empty">
              {document.status === "processing"
                ? "文档仍在解析中，切片生成完成后可预览。"
                : "暂无切片数据。"}
            </p>
          )}
          {!loading && !error && chunks.length > 0 && (
            <ul className="space-y-2" data-testid="chunk-list">
              {chunks.map((chunk) => {
                const expanded = expandedId === chunk.id;
                const preview =
                  chunk.content.length > 160 && !expanded
                    ? `${chunk.content.slice(0, 160)}…`
                    : chunk.content;
                return (
                  <li
                    key={chunk.id}
                    className="rounded-lg border bg-card p-3"
                    data-testid={`chunk-row-${chunk.chunk_index}`}
                  >
                    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      <span className="font-medium text-foreground">
                        #{chunk.chunk_index + 1}
                      </span>
                      <span>{chunk.token_count} tokens</span>
                      {chunk.page_number != null && (
                        <span>第 {chunk.page_number} 页</span>
                      )}
                    </div>
                    <pre className="mt-2 whitespace-pre-wrap break-words font-mono text-xs leading-relaxed text-foreground">
                      {preview}
                    </pre>
                    {chunk.content.length > 160 && (
                      <button
                        type="button"
                        className="mt-2 text-xs text-primary hover:underline"
                        onClick={() =>
                          setExpandedId(expanded ? null : chunk.id)
                        }
                      >
                        {expanded ? "收起" : "展开全文"}
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
