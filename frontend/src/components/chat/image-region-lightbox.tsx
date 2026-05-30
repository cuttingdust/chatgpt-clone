"use client";

import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Loader2, X } from "lucide-react";
import { ImageRegionSelector } from "@/components/chat/image-region-selector";
import { Button } from "@/components/ui/button";
import {
  DEFAULT_REGION_QUESTION,
  cropImageFromUrl,
  type NormalizedRegion,
} from "@/lib/image-region";

export interface ImageRegionConfirmPayload {
  region: NormalizedRegion;
  question: string;
  croppedBlob: Blob;
}

interface ImageRegionLightboxProps {
  open: boolean;
  src: string;
  filename?: string;
  loading?: boolean;
  onClose: () => void;
  onConfirm: (payload: ImageRegionConfirmPayload) => void | Promise<void>;
}

export function ImageRegionLightbox({
  open,
  src,
  filename = "image",
  loading = false,
  onClose,
  onConfirm,
}: ImageRegionLightboxProps) {
  const [region, setRegion] = useState<NormalizedRegion | null>(null);
  const [question, setQuestion] = useState(DEFAULT_REGION_QUESTION);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setRegion(null);
    setQuestion(DEFAULT_REGION_QUESTION);
    setError(null);
    setSubmitting(false);
  }, [open, src]);

  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (e.key === "Escape" && !submitting) onClose();
    },
    [onClose, submitting],
  );

  useEffect(() => {
    if (!open) return;
    document.addEventListener("keydown", handleKeyDown);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = prev;
    };
  }, [open, handleKeyDown]);

  async function handleSubmit() {
    if (!region || submitting || loading) return;
    setSubmitting(true);
    setError(null);
    try {
      const croppedBlob = await cropImageFromUrl(src, region);
      const trimmed = question.trim() || DEFAULT_REGION_QUESTION;
      await onConfirm({ region, question: trimmed, croppedBlob });
    } catch (err) {
      setError((err as Error).message || "圈选处理失败");
      setSubmitting(false);
    }
  }

  if (!open || typeof document === "undefined") return null;

  const busy = submitting || loading;

  return createPortal(
    <div
      className="fixed inset-0 z-[110] flex flex-col bg-black/85 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label={`圈选提问：${filename}`}
      data-testid="image-region-lightbox"
    >
      <div className="mx-auto flex w-full max-w-4xl items-center justify-between gap-2 pb-3 text-white">
        <div>
          <h2 className="text-sm font-medium">圈选提问</h2>
          <p className="text-xs text-white/70">{filename}</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          disabled={busy}
          className="rounded-full bg-white/10 p-2 hover:bg-white/20 disabled:opacity-50"
          aria-label="关闭"
          data-testid="image-region-lightbox-close"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <ImageRegionSelector src={src} alt={filename} value={region} onChange={setRegion} />

      <div className="mx-auto mt-4 w-full max-w-3xl space-y-3">
        <textarea
          className="min-h-[72px] w-full resize-none rounded-xl border border-white/20 bg-black/40 px-3 py-2 text-sm text-white placeholder:text-white/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
          placeholder="关于选中区域的问题…"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={busy}
          data-testid="image-region-question"
        />
        {error && (
          <p className="text-sm text-red-300" data-testid="image-region-error">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose} disabled={busy}>
            取消
          </Button>
          <Button
            type="button"
            onClick={() => void handleSubmit()}
            disabled={!region || busy}
            data-testid="image-region-submit"
          >
            {busy ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                处理中…
              </>
            ) : (
              "提问此区域"
            )}
          </Button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
