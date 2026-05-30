/**
 * Avatar upload flow:
 *  1) ask backend for a presigned PUT URL
 *  2) PUT the raw file bytes directly to MinIO
 *  3) tell backend to persist users.avatar_url
 */

import { apiFetch } from "@/lib/api-client";
import type {
  AvatarConfirmResponse,
  AvatarPresignResponse,
} from "@/types/upload";

export const AVATAR_MAX_BYTES = 2 * 1024 * 1024; // 2 MiB — must match backend
export const AVATAR_ALLOWED_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
] as const;

export type UploadProgress = (loaded: number, total: number) => void;

export interface UploadAvatarOptions {
  token: string;
  file: File;
  onProgress?: UploadProgress;
  signal?: AbortSignal;
}

function validateLocal(file: File) {
  if (!(AVATAR_ALLOWED_TYPES as readonly string[]).includes(file.type)) {
    throw new Error(
      `不支持的文件类型: ${file.type || "未知"}。仅允许 JPG / PNG / WebP。`,
    );
  }
  if (file.size <= 0 || file.size > AVATAR_MAX_BYTES) {
    throw new Error(
      `文件大小 ${(file.size / 1024).toFixed(1)} KiB 超出范围(最大 ${
        AVATAR_MAX_BYTES / 1024 / 1024
      } MiB)`,
    );
  }
}

export function putWithProgress(
  url: string,
  file: File,
  onProgress?: UploadProgress,
  signal?: AbortSignal,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.setRequestHeader("Content-Type", file.type);
    if (onProgress) {
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) onProgress(e.loaded, e.total);
      };
    }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve();
      else reject(new Error(`上传失败 (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("网络错误,上传中断"));
    xhr.onabort = () => reject(new DOMException("aborted", "AbortError"));
    if (signal) {
      if (signal.aborted) {
        xhr.abort();
        return;
      }
      signal.addEventListener("abort", () => xhr.abort(), { once: true });
    }
    xhr.send(file);
  });
}

export async function uploadAvatar({
  token,
  file,
  onProgress,
  signal,
}: UploadAvatarOptions): Promise<string> {
  validateLocal(file);

  const presign = await apiFetch<AvatarPresignResponse>(
    "/api/v1/uploads/avatar/presign",
    {
      method: "POST",
      body: JSON.stringify({
        filename: file.name,
        content_type: file.type,
        size_bytes: file.size,
      }),
    },
    token,
  );

  await putWithProgress(presign.upload_url, file, onProgress, signal);

  const confirm = await apiFetch<AvatarConfirmResponse>(
    "/api/v1/uploads/avatar/confirm",
    {
      method: "POST",
      body: JSON.stringify({ object_key: presign.object_key }),
    },
    token,
  );

  // Cache-bust so <img src> picks up the new file even if MinIO returns
  // the same key (e.g. user re-uploads under the same filename).
  return `${confirm.avatar_url}?t=${Date.now()}`;
}
