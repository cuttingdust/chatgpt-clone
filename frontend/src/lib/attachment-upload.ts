/**
 * Chat message attachments — presign → PUT → confirm (any file type, 20 MiB cap).
 */

import { apiFetch } from "@/lib/api-client";
import { putWithProgress, type UploadProgress } from "@/lib/upload";
import type { ChatAttachment } from "@/types/chat";

export const CHAT_ATTACHMENT_MAX_BYTES = 20 * 1024 * 1024;

interface PresignResponse {
  attachment_id: string;
  object_key: string;
  upload_url: string;
  method: string;
  expires_in: number;
}

export interface UploadChatAttachmentOptions {
  token: string;
  file: File;
  onProgress?: UploadProgress;
  signal?: AbortSignal;
}

function validateLocal(file: File) {
  if (file.size <= 0 || file.size > CHAT_ATTACHMENT_MAX_BYTES) {
    throw new Error(`文件大小超出范围（最大 ${CHAT_ATTACHMENT_MAX_BYTES / 1024 / 1024} MiB）`);
  }
}

export async function uploadChatAttachment({
  token,
  file,
  onProgress,
  signal,
}: UploadChatAttachmentOptions): Promise<ChatAttachment> {
  validateLocal(file);
  const contentType = file.type || "application/octet-stream";

  const presign = await apiFetch<PresignResponse>(
    "/api/v1/uploads/attachments/presign",
    {
      method: "POST",
      body: JSON.stringify({
        filename: file.name,
        content_type: contentType,
        size_bytes: file.size,
      }),
    },
    token,
  );

  await putWithProgress(presign.upload_url, file, onProgress, signal);

  return apiFetch<ChatAttachment>(
    "/api/v1/uploads/attachments/confirm",
    {
      method: "POST",
      body: JSON.stringify({
        attachment_id: presign.attachment_id,
        object_key: presign.object_key,
      }),
    },
    token,
  );
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

const IMAGE_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/gif",
  "image/webp",
  "image/jpg",
]);

export function isImageContentType(contentType: string): boolean {
  const base = contentType.split(";", 1)[0]?.trim().toLowerCase() ?? "";
  return IMAGE_TYPES.has(base);
}

interface DownloadResponse {
  download_url: string;
  filename: string;
  content_type: string;
  expires_in: number;
}

export async function fetchAttachmentDownloadUrl(
  attachmentId: string,
  token: string,
): Promise<DownloadResponse> {
  return apiFetch<DownloadResponse>(
    `/api/v1/uploads/attachments/${attachmentId}/download`,
    {},
    token,
  );
}
