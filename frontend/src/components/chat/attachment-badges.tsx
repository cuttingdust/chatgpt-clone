"use client";

import { useEffect, useState } from "react";
import { ImageIcon, Paperclip } from "lucide-react";
import { fetchAttachmentDownloadUrl, formatFileSize, isImageContentType } from "@/lib/attachment-upload";
import type { ChatAttachment } from "@/types/chat";

function AttachmentImageThumb({
  attachmentId,
  filename,
  token,
  inverted,
  attachment,
  onImageRegionSelect,
}: {
  attachmentId: string;
  filename: string;
  token?: string | null;
  inverted?: boolean;
  attachment?: ChatAttachment;
  onImageRegionSelect?: (attachment: ChatAttachment, imageUrl: string) => void;
}) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!token) return;
    let alive = true;
    void fetchAttachmentDownloadUrl(attachmentId, token)
      .then((res) => {
        if (alive) setUrl(res.download_url);
      })
      .catch(() => {
        if (alive) setFailed(true);
      });
    return () => {
      alive = false;
    };
  }, [attachmentId, token]);

  if (failed || !url) {
    return (
      <span
        className={
          inverted
            ? "inline-flex items-center gap-1 rounded-md bg-primary-foreground/15 px-2 py-0.5 text-xs"
            : "inline-flex items-center gap-1 rounded-md bg-background/80 px-2 py-0.5 text-xs"
        }
      >
        <ImageIcon className="h-3 w-3" />
        {filename}
      </span>
    );
  }

  const imgEl = (
    /* eslint-disable-next-line @next/next/no-img-element */
    <img src={url} alt={filename} className="max-h-40 max-w-full object-contain" />
  );

  if (attachment && onImageRegionSelect) {
    return (
      <button
        type="button"
        onClick={() => onImageRegionSelect(attachment, url)}
        className="group relative block overflow-hidden rounded-lg border text-left"
        title="圈选区域提问"
        data-testid={`attachment-image-${attachmentId}`}
      >
        {imgEl}
        <span className="absolute bottom-1 right-1 rounded bg-black/60 px-1.5 py-0.5 text-[10px] text-white opacity-0 transition group-hover:opacity-100">
          圈选
        </span>
      </button>
    );
  }

  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="block overflow-hidden rounded-lg border"
      data-testid={`attachment-image-${attachmentId}`}
    >
      {imgEl}
    </a>
  );
}

export function AttachmentBadges({
  attachments,
  inverted = false,
  token,
  onImageRegionSelect,
}: {
  attachments: ChatAttachment[];
  inverted?: boolean;
  token?: string | null;
  onImageRegionSelect?: (attachment: ChatAttachment, imageUrl: string) => void;
}) {
  if (!attachments.length) return null;
  return (
    <div className="mb-2 flex flex-wrap gap-2" data-testid="message-attachments">
      {attachments.map((att) =>
        isImageContentType(att.content_type) ? (
          <AttachmentImageThumb
            key={att.id}
            attachmentId={att.id}
            filename={att.filename}
            token={token}
            inverted={inverted}
            attachment={att}
            onImageRegionSelect={onImageRegionSelect}
          />
        ) : (
          <span
            key={att.id}
            className={
              inverted
                ? "inline-flex max-w-full items-center gap-1 rounded-md bg-primary-foreground/15 px-2 py-0.5 text-xs"
                : "inline-flex max-w-full items-center gap-1 rounded-md bg-background/80 px-2 py-0.5 text-xs"
            }
            title={att.content_type}
          >
            <Paperclip className="h-3 w-3 shrink-0" />
            <span className="truncate">{att.filename}</span>
            <span className="opacity-70">({formatFileSize(att.size_bytes)})</span>
          </span>
        ),
      )}
    </div>
  );
}
