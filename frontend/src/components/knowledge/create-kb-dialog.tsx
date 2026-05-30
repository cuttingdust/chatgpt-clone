"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface CreateKbDialogProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: { name: string; description: string }) => Promise<void>;
}

export function CreateKbDialog({ open, onClose, onSubmit }: CreateKbDialogProps) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!open) return null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setError("请输入知识库名称");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      await onSubmit({ name: trimmed, description: description.trim() });
      setName("");
      setDescription("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-kb-title"
      data-testid="create-kb-dialog"
      onClick={onClose}
    >
      <form
        className="w-full max-w-md rounded-lg border bg-card p-6 shadow-lg"
        onClick={(e) => e.stopPropagation()}
        onSubmit={(e) => void handleSubmit(e)}
      >
        <h2 id="create-kb-title" className="mb-4 text-lg font-semibold">
          新建知识库
        </h2>
        <div className="space-y-4">
          <div className="space-y-2">
            <label htmlFor="kb-name" className="text-sm font-medium">
              名称
            </label>
            <Input
              id="kb-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="例如：产品文档、FAQ"
              maxLength={100}
              data-testid="kb-name-input"
              autoFocus
            />
          </div>
          <div className="space-y-2">
            <label htmlFor="kb-desc" className="text-sm font-medium">
              描述（可选）
            </label>
            <Input
              id="kb-desc"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="简要说明用途"
              maxLength={500}
              data-testid="kb-desc-input"
            />
          </div>
          {error && (
            <p className="text-sm text-red-600" role="alert" data-testid="kb-create-error">
              {error}
            </p>
          )}
        </div>
        <div className="mt-6 flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose} disabled={loading}>
            取消
          </Button>
          <Button type="submit" disabled={loading} data-testid="kb-create-submit">
            {loading ? "创建中…" : "创建"}
          </Button>
        </div>
      </form>
    </div>
  );
}
