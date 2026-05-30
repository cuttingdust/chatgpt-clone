"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, BookOpen, FileText, Loader2, Plus, Trash2 } from "lucide-react";
import { AuthGuard } from "@/components/auth/auth-guard";
import { CreateKbDialog } from "@/components/knowledge/create-kb-dialog";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import { deleteKnowledgeBase } from "@/lib/knowledge";
import { useAuthStore } from "@/stores/auth-store";
import type { KnowledgeBase } from "@/types/knowledge";
import { cn } from "@/lib/utils";

const STATUS_LABEL: Record<KnowledgeBase["status"], string> = {
  ready: "就绪",
  processing: "处理中",
  empty: "空",
};

function statusClass(status: KnowledgeBase["status"]) {
  if (status === "ready") return "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300";
  if (status === "processing") return "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300";
  return "bg-muted text-muted-foreground";
}

export default function KnowledgeListPage() {
  const token = useAuthStore((s) => s.accessToken);
  const [items, setItems] = useState<KnowledgeBase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    setError(null);
    try {
      const data = await apiFetch<KnowledgeBase[]>("/api/v1/knowledge-bases", {}, token);
      setItems(data);
    } catch (e) {
      setError((e as Error).message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleCreate(payload: { name: string; description: string }) {
    const kb = await apiFetch<KnowledgeBase>(
      "/api/v1/knowledge-bases",
      {
        method: "POST",
        body: JSON.stringify({
          name: payload.name,
          description: payload.description || null,
        }),
      },
      token,
    );
    setItems((prev) => [kb, ...prev]);
  }

  async function handleDelete(kb: KnowledgeBase) {
    if (!token) return;
    if (
      !window.confirm(
        `确定删除知识库「${kb.name}」？其中的 ${kb.document_count} 个文档将一并删除，且不可恢复。`,
      )
    ) {
      return;
    }
    setDeletingId(kb.id);
    setError(null);
    try {
      await deleteKnowledgeBase(token, kb.id);
      setItems((prev) => prev.filter((k) => k.id !== kb.id));
    } catch (e) {
      setError((e as Error).message || "删除失败");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <AuthGuard>
      <div className="mx-auto max-w-3xl px-6 py-10">
        <Link
          href="/chat"
          className="mb-6 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          返回对话
        </Link>

        <div className="mb-8 flex items-start justify-between gap-4">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-semibold">
              <BookOpen className="h-7 w-7" />
              知识库
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              上传文档并向量化后，可在对话中检索引用（Phase 3 RAG）。
            </p>
          </div>
          <Button onClick={() => setDialogOpen(true)} data-testid="kb-create-btn">
            <Plus className="mr-2 h-4 w-4" />
            新建
          </Button>
        </div>

        {error && (
          <div
            className="mb-4 rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700"
            role="alert"
          >
            {error}
          </div>
        )}

        {loading ? (
          <div className="flex items-center gap-2 text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            加载中…
          </div>
        ) : items.length === 0 ? (
          <div
            className="rounded-lg border border-dashed p-10 text-center text-muted-foreground"
            data-testid="kb-empty-state"
          >
            <BookOpen className="mx-auto mb-3 h-10 w-10 opacity-40" />
            <p className="text-sm">还没有知识库，点击「新建」开始。</p>
          </div>
        ) : (
          <ul className="space-y-3" data-testid="kb-list">
            {items.map((kb) => (
              <li
                key={kb.id}
                className="flex items-stretch gap-2 rounded-lg border bg-card transition hover:border-primary/30"
                data-testid={`kb-item-${kb.id}`}
              >
                <Link
                  href={`/knowledge/${kb.id}`}
                  className="min-w-0 flex-1 p-4 hover:bg-accent/30"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <h2 className="truncate font-medium">{kb.name}</h2>
                      {kb.description && (
                        <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">
                          {kb.description}
                        </p>
                      )}
                      <div className="mt-2 flex items-center gap-3 text-xs text-muted-foreground">
                        <span className="inline-flex items-center gap-1">
                          <FileText className="h-3.5 w-3.5" />
                          {kb.document_count} 文档
                        </span>
                        <span>{kb.chunk_count} 切片</span>
                      </div>
                    </div>
                    <span
                      className={cn(
                        "shrink-0 rounded px-2 py-0.5 text-xs font-medium",
                        statusClass(kb.status),
                      )}
                    >
                      {STATUS_LABEL[kb.status]}
                    </span>
                  </div>
                </Link>
                <div className="flex items-start p-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="text-muted-foreground hover:text-red-600"
                    disabled={deletingId === kb.id}
                    aria-label={`删除知识库 ${kb.name}`}
                    data-testid={`kb-delete-${kb.id}`}
                    onClick={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      void handleDelete(kb);
                    }}
                  >
                    {deletingId === kb.id ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Trash2 className="h-4 w-4" />
                    )}
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      <CreateKbDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        onSubmit={handleCreate}
      />
    </AuthGuard>
  );
}
