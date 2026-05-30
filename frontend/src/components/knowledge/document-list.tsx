"use client";

import { useState } from "react";
import { Download, Eye, FileText, Layers, Loader2, Trash2 } from "lucide-react";
import { ChunkPreviewPanel } from "@/components/knowledge/chunk-preview-panel";
import { DocumentPreviewDialog } from "@/components/knowledge/document-preview-dialog";
import { Button } from "@/components/ui/button";
import {
  downloadDocumentFile,
  openDocumentInline,
} from "@/lib/document-upload";
import type { Document, DocumentStatus } from "@/types/knowledge";

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KiB`;
  return `${(n / 1024 / 1024).toFixed(1)} MiB`;
}

function statusLabel(status: DocumentStatus): string {
  switch (status) {
    case "pending":
      return "等待中";
    case "processing":
      return "解析中";
    case "ready":
      return "就绪";
    case "error":
      return "失败";
    default:
      return status;
  }
}

function statusClass(status: DocumentStatus): string {
  switch (status) {
    case "ready":
      return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200";
    case "processing":
      return "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200";
    case "error":
      return "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200";
    default:
      return "bg-muted text-muted-foreground";
  }
}

interface DocumentListProps {
  kbId: string;
  token: string;
  documents: Document[];
  loading?: boolean;
  deletingId?: string | null;
  onDelete?: (doc: Document) => void;
  onError?: (message: string) => void;
}

export function DocumentList({
  kbId,
  token,
  documents,
  loading,
  deletingId,
  onDelete,
  onError,
}: DocumentListProps) {
  const [actionId, setActionId] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [downloadProgress, setDownloadProgress] = useState(0);
  const [preview, setPreview] = useState<{
    filename: string;
    contentType: string;
    documentId: string;
  } | null>(null);
  const [chunkDoc, setChunkDoc] = useState<Document | null>(null);

  async function handleView(doc: Document) {
    if (doc.status === "processing") {
      onError?.("文档仍在解析中，请稍后再查看");
      return;
    }
    setActionId(doc.id);
    try {
      if (doc.content_type === "application/pdf") {
        const objectUrl = await openDocumentInline(token, kbId, doc.id);
        window.open(objectUrl, "_blank", "noopener,noreferrer");
        window.setTimeout(() => URL.revokeObjectURL(objectUrl), 120_000);
        return;
      }
      if (
        doc.content_type.startsWith("text/") ||
        doc.content_type.includes("markdown") ||
        /\.(md|markdown|txt)$/i.test(doc.filename)
      ) {
        setPreview({
          filename: doc.filename,
          contentType: doc.content_type,
          documentId: doc.id,
        });
        return;
      }
      onError?.("此文件类型暂不支持在线预览，请下载查看");
    } catch (e) {
      onError?.((e as Error).message || "无法打开文档");
    } finally {
      setActionId(null);
    }
  }

  async function handleDownload(doc: Document) {
    if (doc.status === "processing") {
      onError?.("文档仍在解析中，请稍后再下载");
      return;
    }
    setDownloadingId(doc.id);
    setDownloadProgress(0);
    try {
      await downloadDocumentFile(
        token,
        kbId,
        doc.id,
        doc.filename,
        (loaded, total) =>
          setDownloadProgress(Math.min(100, Math.round((loaded / total) * 100))),
        doc.size_bytes,
      );
    } catch (e) {
      onError?.((e as Error).message || "下载失败");
    } finally {
      setDownloadingId(null);
      setDownloadProgress(0);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" />
        加载文档列表…
      </div>
    );
  }

  if (documents.length === 0) {
    return (
      <p
        className="py-6 text-center text-sm text-muted-foreground"
        data-testid="doc-list-empty"
      >
        暂无文档，请上传 PDF 或 Markdown 文件。
      </p>
    );
  }

  return (
    <>
      <ul className="divide-y rounded-lg border" data-testid="doc-list">
        {documents.map((doc) => (
          <li
            key={doc.id}
            className="flex items-start gap-3 px-4 py-3"
            data-testid={`doc-row-${doc.id}`}
          >
            <FileText className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="truncate font-medium">{doc.filename}</span>
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${statusClass(doc.status)}`}
                  data-testid={`doc-status-${doc.id}`}
                >
                  {doc.status === "processing" && (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  )}
                  {statusLabel(doc.status)}
                </span>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                {formatBytes(doc.size_bytes)}
                {doc.status === "ready" && doc.chunk_count > 0 && (
                  <> · {doc.chunk_count} 切片</>
                )}
                {doc.error_message && (
                  <span className="text-red-600"> · {doc.error_message}</span>
                )}
              </p>
              {downloadingId === doc.id && (
                <div className="mt-2 flex items-center gap-2">
                  <div
                    className="h-1.5 flex-1 max-w-xs overflow-hidden rounded-full bg-muted"
                    data-testid={`doc-download-progress-${doc.id}`}
                  >
                    <div
                      className="h-full bg-primary transition-all"
                      style={{ width: `${downloadProgress}%` }}
                    />
                  </div>
                  <span className="text-xs text-muted-foreground">
                    下载中 {downloadProgress}%
                  </span>
                </div>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-1">
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="text-muted-foreground"
                disabled={
                  actionId === doc.id ||
                  downloadingId === doc.id ||
                  doc.status === "processing"
                }
                aria-label={`查看 ${doc.filename}`}
                data-testid={`doc-view-${doc.id}`}
                onClick={() => void handleView(doc)}
              >
                {actionId === doc.id ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="text-muted-foreground"
                disabled={
                  doc.status !== "ready" ||
                  doc.chunk_count === 0
                }
                aria-label={`查看切片 ${doc.filename}`}
                data-testid={`doc-chunks-${doc.id}`}
                onClick={() => setChunkDoc(doc)}
              >
                <Layers className="h-4 w-4" />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="text-muted-foreground"
                disabled={
                  actionId === doc.id ||
                  downloadingId === doc.id ||
                  doc.status === "processing"
                }
                aria-label={`下载 ${doc.filename}`}
                data-testid={`doc-download-${doc.id}`}
                onClick={() => void handleDownload(doc)}
              >
                {downloadingId === doc.id ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Download className="h-4 w-4" />
                )}
              </Button>
              {onDelete && (
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="text-muted-foreground hover:text-red-600"
                  disabled={deletingId === doc.id}
                  aria-label={`删除 ${doc.filename}`}
                  data-testid={`doc-delete-${doc.id}`}
                  onClick={() => {
                    if (
                      window.confirm(
                        `确定删除「${doc.filename}」？此操作不可恢复。`,
                      )
                    ) {
                      onDelete(doc);
                    }
                  }}
                >
                  {deletingId === doc.id ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Trash2 className="h-4 w-4" />
                  )}
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>

      <ChunkPreviewPanel
        open={chunkDoc !== null}
        document={chunkDoc}
        kbId={kbId}
        token={token}
        onClose={() => setChunkDoc(null)}
      />

      <DocumentPreviewDialog
        open={preview !== null}
        filename={preview?.filename ?? ""}
        contentType={preview?.contentType ?? ""}
        token={token}
        kbId={kbId}
        documentId={preview?.documentId ?? ""}
        onClose={() => setPreview(null)}
      />
    </>
  );
}
