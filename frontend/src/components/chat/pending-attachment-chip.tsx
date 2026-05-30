"use client";

import { useEffect, useState } from "react";
import { Crop, Paperclip, X } from "lucide-react";
import {
  fetchAttachmentDownloadUrl,
  formatFileSize,
  isImageContentType,
} from "@/lib/attachment-upload";
import type { ChatAttachment } from "@/types/chat";

export function PendingAttachmentChip({
  attachment,
  token,
  onRemove,
  onRegionSelect,
}: {
  attachment: ChatAttachment;
  token?: string | null;
  onRemove: () => void;
  onRegionSelect?: (attachment: ChatAttachment, imageUrl: string) => void;
}) {
  const isImage = isImageContentType(attachment.content_type);
  const [thumbUrl, setThumbUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!isImage || !token || !onRegionSelect) return;
    let alive = true;
    void fetchAttachmentDownloadUrl(attachment.id, token)
      .then((res) => {
        if (alive) setThumbUrl(res.download_url);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [attachment.id, isImage, onRegionSelect, token]);

  if (isImage && thumbUrl && onRegionSelect) {
    return (
      <div
        className="inline-flex items-center gap-2 rounded-lg border bg-muted p-1.5 text-xs"
        data-testid={`pending-attachment-${attachment.id}`}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={thumbUrl}
          alt={attachment.filename}
          className="h-12 w-12 rounded object-cover"
        />
        <div className="flex min-w-0 flex-col gap-1">
          <span className="max-w-[120px] truncate font-medium">{attachment.filename}</span>
          <button
            type="button"
            className="inline-flex items-center gap-1 rounded-md bg-background px-2 py-0.5 hover:bg-accent"
            onClick={() => onRegionSelect(attachment, thumbUrl)}
            data-testid="image-region-open-btn"
          >
            <Crop className="h-3 w-3" />
            圈选
          </button>
        </div>
        <button
          type="button"
          className="rounded p-0.5 hover:bg-background"
          aria-label={`移除 ${attachment.filename}`}
          onClick={onRemove}
        >
          <X className="h-3 w-3" />
        </button>
      </div>
    );
  }

  return (
    <span
      className="inline-flex items-center gap-1 rounded-full border bg-muted px-2 py-1 text-xs"
      data-testid={`pending-attachment-${attachment.id}`}
    >
      <Paperclip className="h-3 w-3 shrink-0" />
      <span className="max-w-[160px] truncate">{attachment.filename}</span>
      <span className="text-muted-foreground">({formatFileSize(attachment.size_bytes)})</span>
      <button
        type="button"
        className="rounded p-0.5 hover:bg-background"
        aria-label={`移除 ${attachment.filename}`}
        onClick={onRemove}
      >
        <X className="h-3 w-3" />
      </button>
    </span>
  );
}
