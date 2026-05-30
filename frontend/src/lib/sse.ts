import { refreshAccessToken } from "@/lib/auth-session";
import { injectTraceHeadersRecord } from "@/lib/telemetry";

function formatApiErrorDetail(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            return String((item as { msg: unknown }).msg);
          }
          return String(item);
        })
        .join("; ");
    }
  }
  return `请求失败 (${status})`;
}

export interface SseEvent {
  event: string;
  data: Record<string, unknown>;
}

export async function* parseSseStream(
  response: Response,
): AsyncGenerator<SseEvent, void, unknown> {
  const reader = response.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";

    for (const part of parts) {
      if (!part.trim()) continue;
      let event = "message";
      let dataStr = "";
      for (const line of part.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        if (line.startsWith("data:")) dataStr += line.slice(5).trim();
      }
      if (dataStr) {
        yield { event, data: JSON.parse(dataStr) as Record<string, unknown> };
      }
    }
  }
}

interface StreamOptions {
  body: Record<string, unknown>;
  token: string | null;
  signal?: AbortSignal;
  onEvent: (event: SseEvent) => void;
}

async function streamPostOnce(url: string, opts: StreamOptions): Promise<void> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (opts.token) headers.Authorization = `Bearer ${opts.token}`;
  injectTraceHeadersRecord(headers);

  const res = await fetch(url, {
    method: "POST",
    headers,
    body: JSON.stringify(opts.body),
    signal: opts.signal,
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    const message = formatApiErrorDetail(errBody, res.status);
    const err = new Error(message) as Error & { status?: number; retryAfter?: number };
    err.status = res.status;
    const retryAfter = res.headers.get("Retry-After");
    if (retryAfter) {
      const sec = Number.parseInt(retryAfter, 10);
      if (!Number.isNaN(sec)) err.retryAfter = sec;
    }
    throw err;
  }

  for await (const evt of parseSseStream(res)) {
    opts.onEvent(evt);
  }
}

/**
 * Stream POST with one automatic retry on transient network errors.
 * - 4xx / 5xx with a JSON body: surface immediately (no retry)
 * - Abort (user pressed stop): surface immediately
 * - Network "failed to fetch" / connection reset: retry once after 800ms
 */
async function streamPostWithRetry(
  url: string,
  opts: StreamOptions,
  authRetried = false,
): Promise<void> {
  try {
    await streamPostOnce(url, opts);
  } catch (e) {
    const err = e as Error & { status?: number };
    const aborted =
      err.name === "AbortError" || opts.signal?.aborted === true;

    if (err.status === 401 && !authRetried) {
      const newToken = await refreshAccessToken();
      if (newToken) {
        return streamPostWithRetry(url, { ...opts, token: newToken }, true);
      }
    }

    const isHttpError = typeof err.status === "number";
    if (aborted || isHttpError) throw err;
    // transient network — wait and try once more
    await new Promise((r) => setTimeout(r, 800));
    await streamPostOnce(url, opts);
  }
}

const API_BASE = () => process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function streamChatMessage(
  conversationId: string,
  content: string,
  token: string | null,
  onEvent: (event: SseEvent) => void,
  signal?: AbortSignal,
  options?: { knowledge_base_id?: string | null; attachment_ids?: string[] },
): Promise<void> {
  const body: Record<string, unknown> = { content };
  if (options?.knowledge_base_id) {
    body.knowledge_base_id = options.knowledge_base_id;
  }
  if (options?.attachment_ids?.length) {
    body.attachment_ids = options.attachment_ids;
  }
  await streamPostWithRetry(
    `${API_BASE()}/api/v1/conversations/${conversationId}/messages`,
    { body, token, signal, onEvent },
  );
}

export async function streamRegenerate(
  conversationId: string,
  token: string | null,
  onEvent: (event: SseEvent) => void,
  signal?: AbortSignal,
  options?: { knowledge_base_id?: string | null },
): Promise<void> {
  const body: Record<string, unknown> = {};
  if (options?.knowledge_base_id) {
    body.knowledge_base_id = options.knowledge_base_id;
  }
  await streamPostWithRetry(
    `${API_BASE()}/api/v1/conversations/${conversationId}/regenerate`,
    { body, token, signal, onEvent },
  );
}
