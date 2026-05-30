"use client";

import { useEffect, useState } from "react";
import { Loader2, X } from "lucide-react";
import { MarkdownRenderer } from "@/components/chat/markdown-renderer";
import { Button } from "@/components/ui/button";
import { fetchDocumentText } from "@/lib/document-upload";
import { cn } from "@/lib/utils";

interface DocumentPreviewDialogProps {
  open: boolean;
  filename: string;
  contentType: string;
  token: string;
  kbId: string;
  documentId: string;
  onClose: () => void;
}

export function DocumentPreviewDialog({
  open,
  filename,
  contentType,
  token,
  kbId,
  documentId,
  onClose,
}: DocumentPreviewDialogProps) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState("");

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setError(null);
    setText("");
    void fetchDocumentText(token, kbId, documentId)
      .then(setText)
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false));
  }, [open, token, kbId, documentId]);

  if (!open) return null;

  const isMarkdown =
    contentType.includes("markdown") || /\.md$/i.test(filename);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="doc-preview-title"
      data-testid="doc-preview-dialog"
      onClick={onClose}
    >
      <div
        className={cn(
          "flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-lg border shadow-2xl",
          "bg-card text-card-foreground",
        )}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex shrink-0 items-center justify-between border-b bg-card px-4 py-3">
          <h2 id="doc-preview-title" className="truncate text-sm font-semibold">
            {filename}
          </h2>
          <Button type="button" variant="ghost" size="icon" onClick={onClose}>
            <X className="h-4 w-4" />
          </Button>
        </div>
        <div className="min-h-0 flex-1 overflow-auto bg-background p-4 text-foreground">
          {loading && (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              加载中…
            </div>
          )}
          {error && (
            <p className="text-sm text-red-600 dark:text-red-400" role="alert">
              {error}
            </p>
          )}
          {!loading && !error && isMarkdown && (
            <MarkdownRenderer
              content={text}
              className="text-foreground [&_a]:text-blue-600 dark:[&_a]:text-blue-400"
            />
          )}
          {!loading && !error && !isMarkdown && (
            <pre
              className={cn(
                "whitespace-pre-wrap break-words rounded-md border bg-muted/40 p-4",
                "font-mono text-sm leading-relaxed text-foreground",
              )}
            >
              {text}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
