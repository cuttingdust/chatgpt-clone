import { refreshAccessToken } from "@/lib/auth-session";
import { injectTraceHeaders } from "@/lib/telemetry";
import { useAuthStore } from "@/stores/auth-store";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export function getApiBase(): string {
  return API_BASE;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
  retried = false,
): Promise<T> {
  const authToken = token ?? useAuthStore.getState().accessToken;
  const headers = new Headers(options.headers);
  const method = (options.method ?? "GET").toUpperCase();
  const hasBody = options.body != null && options.body !== "";
  if (hasBody && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (authToken) headers.set("Authorization", `Bearer ${authToken}`);
  injectTraceHeaders(headers);

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...options, method, headers });
  } catch (e) {
    const msg = e instanceof Error ? e.message : "Network error";
    if (msg === "Failed to fetch") {
      throw new Error(
        `无法连接后端 (${API_BASE})。请确认 uvicorn 已启动且 NEXT_PUBLIC_API_BASE_URL 配置正确。`,
      );
    }
    throw e;
  }
  if (res.status === 401 && !retried) {
    const newToken = await refreshAccessToken();
    if (newToken) return apiFetch<T>(path, options, newToken, true);
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "Request failed");
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}
