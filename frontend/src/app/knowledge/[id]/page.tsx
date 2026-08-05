"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, BookOpen, Loader2, Trash2 } from "lucide-react";
import { AuthGuard } from "@/components/auth/auth-guard";
import { DocumentList } from "@/components/knowledge/document-list";
import { DocumentUploader } from "@/components/knowledge/document-uploader";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import { listDocuments, deleteDocument } from "@/lib/document-upload";
import { deleteKnowledgeBase } from "@/lib/knowledge";
import { useAuthStore } from "@/stores/auth-store";
import type { Document, KnowledgeBase } from "@/types/knowledge";

const POLL_MS = 2000;

export default function KnowledgeDetailPage() {
  const router = useRouter();
  const { id: knowledgeBaseId } = useParams<{ id: string }>();
  const token = useAuthStore((s) => s.accessToken);
  const [kb, setKb] = useState<KnowledgeBase | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [docsLoading, setDocsLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deletingKb, setDeletingKb] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const loadKb = useCallback(async () => {
    if (!token) return;
    setError(null);
    try {
      const data = await apiFetch<KnowledgeBase>(
        `/api/v1/knowledge-bases/${knowledgeBaseId}`,
        {},
        token,
      );
      setKb(data);
    } catch (e) {
      setError((e as Error).message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [token, knowledgeBaseId]);

  const loadDocuments = useCallback(async () => {
    if (!token) return;
    try {
      const rows = await listDocuments(token, knowledgeBaseId);
      setDocuments(rows);
    } catch (e) {
      setError((e as Error).message || "文档列表加载失败");
    } finally {
      setDocsLoading(false);
    }
  }, [token, knowledgeBaseId]);

  const refreshAll = useCallback(async () => {
    await Promise.all([loadKb(), loadDocuments()]);
  }, [loadKb, loadDocuments]);

  useEffect(() => {
    void loadKb();
    void loadDocuments();
  }, [loadKb, loadDocuments]);

  const hasProcessing = documents.some((d) => d.status === "processing");

  useEffect(() => {
    if (!token || !hasProcessing) {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
      return;
    }
    pollRef.current = setInterval(() => {
      void refreshAll();
    }, POLL_MS);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [token, hasProcessing, refreshAll]);

  function handleUploaded(doc: Document) {
    setDocuments((prev) => [doc, ...prev.filter((d) => d.id !== doc.id)]);
    void loadKb();
  }

  async function handleDelete(doc: Document) {
    if (!token) return;
    setDeletingId(doc.id);
    setError(null);
    try {
      await deleteDocument(token, knowledgeBaseId, doc.id);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
      await loadKb();
    } catch (e) {
      setError((e as Error).message || "删除失败");
    } finally {
      setDeletingId(null);
    }
  }

  async function handleDeleteKb() {
    if (!token || !kb) return;
    if (
      !window.confirm(
        `确定删除知识库「${kb.name}」？其中的 ${kb.document_count} 个文档将一并删除，且不可恢复。`,
      )
    ) {
      return;
    }
    setDeletingKb(true);
    setError(null);
    try {
      await deleteKnowledgeBase(token, knowledgeBaseId);
      router.push("/knowledge");
    } catch (e) {
      setError((e as Error).message || "删除知识库失败");
    } finally {
      setDeletingKb(false);
    }
  }

  return (
    <AuthGuard>
      <div className="mx-auto max-w-3xl px-6 py-10">
        <Link
          href="/knowledge"
          className="mb-6 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          返回知识库列表
        </Link>

        {loading && (
          <div className="flex items-center gap-2 text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            加载中…
          </div>
        )}

        {error && (
          <div
            className="rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700"
            role="alert"
            data-testid="kb-detail-error"
          >
            {error}
          </div>
        )}

        {kb && token && (
          <>
            <div className="flex items-start justify-between gap-4">
              <div>
                <h1 className="flex items-center gap-2 text-2xl font-semibold">
                  <BookOpen className="h-7 w-7" />
                  {kb.name}
                </h1>
                {kb.description && (
                  <p className="mt-2 text-sm text-muted-foreground">{kb.description}</p>
                )}
                <p className="mt-2 text-xs text-muted-foreground">
                  {kb.document_count} 文档 · {kb.chunk_count} 切片
                  {kb.status === "processing" && " · 知识库解析中…"}
                </p>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="text-red-600 hover:text-red-700"
                disabled={deletingKb}
                data-testid="kb-delete-btn"
                onClick={() => void handleDeleteKb()}
              >
                {deletingKb ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Trash2 className="mr-2 h-4 w-4" />
                )}
                删除知识库
              </Button>
            </div>

            <section className="mt-8 space-y-6" data-testid="kb-documents-section">
              <DocumentUploader
                kbId={knowledgeBaseId}
                token={token}
                onUploaded={handleUploaded}
              />
              <DocumentList
                kbId={knowledgeBaseId}
                token={token}
                documents={documents}
                loading={docsLoading}
                deletingId={deletingId}
                onDelete={handleDelete}
                onError={setError}
              />
            </section>
          </>
        )}
      </div>
    </AuthGuard>
  );
}
