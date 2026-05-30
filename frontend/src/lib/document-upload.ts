/**
 * Knowledge-base document upload (PDF / Markdown / plain text):
 *  presign → PUT to MinIO → confirm → backend mock ingest
 */

import { apiFetch, getApiBase } from "@/lib/api-client";
import { refreshAccessToken } from "@/lib/auth-session";
import { putWithProgress, type UploadProgress } from "@/lib/upload";
import type { Document, DocumentDownloadInfo, DocumentPresignResponse, DocumentChunk } from "@/types/knowledge";

export const DOC_MAX_BYTES = 20 * 1024 * 1024;
export const DOC_ALLOWED_TYPES = [
  "application/pdf",
  "text/markdown",
  "text/plain",
  "text/x-markdown",
] as const;
export const DOC_ACCEPT = ".pdf,.md,.markdown,.txt,text/markdown,text/plain,application/pdf";

export interface UploadDocumentOptions {
  token: string;
  kbId: string;
  file: File;
  onProgress?: UploadProgress;
  signal?: AbortSignal;
}

function validateLocal(file: File) {
  const ext = file.name.includes(".")
    ? file.name.split(".").pop()?.toLowerCase()
    : "";
  const extOk = ext && ["pdf", "md", "markdown", "txt"].includes(ext);
  const typeOk = (DOC_ALLOWED_TYPES as readonly string[]).includes(file.type);
  if (!typeOk && !extOk) {
    throw new Error(
      `不支持的文件类型。仅允许 PDF、Markdown (.md) 或纯文本 (.txt)。`,
    );
  }
  if (file.size <= 0 || file.size > DOC_MAX_BYTES) {
    throw new Error(
      `文件大小超出范围(最大 ${DOC_MAX_BYTES / 1024 / 1024} MiB)`,
    );
  }
}

export type DownloadProgress = (loaded: number, total: number) => void;

async function readResponseWithProgress(
  res: Response,
  onProgress?: DownloadProgress,
  expectedTotal?: number,
): Promise<Blob> {
  const headerTotal = Number(res.headers.get("Content-Length") ?? 0);
  const total = headerTotal > 0 ? headerTotal : (expectedTotal ?? 0);
  const reader = res.body?.getReader();
  if (!reader) {
    return res.blob();
  }

  const chunks: BlobPart[] = [];
  let loaded = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    loaded += value.length;
    onProgress?.(loaded, total > 0 ? total : Math.max(loaded, 1));
  }

  return new Blob(chunks, {
    type: res.headers.get("Content-Type") ?? undefined,
  });
}

async function fetchDocumentContent(
  token: string,
  kbId: string,
  documentId: string,
  inline = false,
  retried = false,
  onProgress?: DownloadProgress,
  expectedSize?: number,
): Promise<{ blob: Blob; filename: string; contentType: string }> {
  const params = inline ? "?inline=true" : "";
  const url = `${getApiBase()}/api/v1/knowledge-bases/${kbId}/documents/${documentId}/content${params}`;
  const headers: HeadersInit = {};
  if (token) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(url, { headers });
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Network error";
    throw new Error(msg === "Failed to fetch" ? "无法连接后端下载文件" : msg);
  }

  if (res.status === 401 && !retried) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      return fetchDocumentContent(
        newToken,
        kbId,
        documentId,
        inline,
        true,
        onProgress,
        expectedSize,
      );
    }
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(String(err.detail ?? `下载失败 (${res.status})`));
  }

  let blob: Blob;
  try {
    blob = await readResponseWithProgress(res, onProgress, expectedSize);
  } catch (e) {
    const msg = e instanceof Error ? e.message : "读取文件失败";
    throw new Error(msg === "Failed to fetch" ? "下载中断，请重试" : msg);
  }
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
  const asciiMatch = disposition.match(/filename="([^"]+)"/i);
  const filename = utf8Match
    ? decodeURIComponent(utf8Match[1])
    : asciiMatch?.[1] ?? "download";

  return {
    blob,
    filename,
    contentType: res.headers.get("Content-Type") ?? blob.type ?? "application/octet-stream",
  };
}

function triggerBlobDownload(blob: Blob, filename: string) {
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  anchor.rel = "noopener";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
}

export async function uploadDocument({
  token,
  kbId,
  file,
  onProgress,
  signal,
}: UploadDocumentOptions): Promise<Document> {
  validateLocal(file);
  const contentType =
    file.type ||
    (file.name.endsWith(".pdf")
      ? "application/pdf"
      : file.name.endsWith(".txt")
        ? "text/plain"
        : "text/markdown");

  const presign = await apiFetch<DocumentPresignResponse>(
    `/api/v1/knowledge-bases/${kbId}/documents/presign`,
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

  return apiFetch<Document>(
    `/api/v1/knowledge-bases/${kbId}/documents/confirm`,
    {
      method: "POST",
      body: JSON.stringify({
        document_id: presign.document_id,
        object_key: presign.object_key,
        filename: file.name,
        content_type: contentType,
        size_bytes: file.size,
      }),
    },
    token,
  );
}

export async function listDocuments(
  token: string,
  kbId: string,
): Promise<Document[]> {
  return apiFetch<Document[]>(
    `/api/v1/knowledge-bases/${kbId}/documents`,
    {},
    token,
  );
}

export async function deleteDocument(
  token: string,
  kbId: string,
  documentId: string,
): Promise<void> {
  await apiFetch<void>(
    `/api/v1/knowledge-bases/${kbId}/documents/${documentId}`,
    { method: "DELETE" },
    token,
  );
}

export async function getDocumentDownload(
  token: string,
  kbId: string,
  documentId: string,
): Promise<DocumentDownloadInfo> {
  return apiFetch<DocumentDownloadInfo>(
    `/api/v1/knowledge-bases/${kbId}/documents/${documentId}/download`,
    {},
    token,
  );
}

export async function downloadDocumentFile(
  token: string,
  kbId: string,
  documentId: string,
  preferredFilename?: string,
  onProgress?: DownloadProgress,
  expectedSize?: number,
): Promise<void> {
  const { blob, filename } = await fetchDocumentContent(
    token,
    kbId,
    documentId,
    false,
    false,
    onProgress,
    expectedSize,
  );
  onProgress?.(blob.size, blob.size);
  triggerBlobDownload(blob, preferredFilename ?? filename);
}

export async function openDocumentInline(
  token: string,
  kbId: string,
  documentId: string,
): Promise<string> {
  const { blob } = await fetchDocumentContent(token, kbId, documentId, true);
  return URL.createObjectURL(blob);
}

export async function fetchDocumentText(
  token: string,
  kbId: string,
  documentId: string,
): Promise<string> {
  const { blob } = await fetchDocumentContent(token, kbId, documentId, true);
  return blob.text();
}

export async function listDocumentChunks(
  token: string,
  kbId: string,
  documentId: string,
): Promise<DocumentChunk[]> {
  return apiFetch<DocumentChunk[]>(
    `/api/v1/knowledge-bases/${kbId}/documents/${documentId}/chunks`,
    {},
    token,
  );
}
