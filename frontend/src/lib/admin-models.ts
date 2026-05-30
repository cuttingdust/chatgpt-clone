import { apiFetch } from "@/lib/api-client";
import type { AdminModelInfo, ApiKeyCreated, PlatformApiKey, ProviderStatus } from "@/types/admin-models";

export async function listAdminModels(token?: string | null): Promise<AdminModelInfo[]> {
  return apiFetch<AdminModelInfo[]>("/api/v1/admin/models", {}, token);
}

export async function setModelEnabled(
  modelId: string,
  enabled: boolean,
  token?: string | null,
): Promise<AdminModelInfo> {
  return apiFetch<AdminModelInfo>(
    `/api/v1/admin/models/${encodeURIComponent(modelId)}`,
    { method: "PATCH", body: JSON.stringify({ enabled }) },
    token,
  );
}

export async function listProviders(token?: string | null): Promise<ProviderStatus[]> {
  return apiFetch<ProviderStatus[]>("/api/v1/admin/providers", {}, token);
}

export async function listPlatformApiKeys(token?: string | null): Promise<PlatformApiKey[]> {
  return apiFetch<PlatformApiKey[]>("/api/v1/admin/api-keys", {}, token);
}

export async function createPlatformApiKey(
  name: string,
  token?: string | null,
): Promise<ApiKeyCreated> {
  return apiFetch<ApiKeyCreated>(
    "/api/v1/admin/api-keys",
    { method: "POST", body: JSON.stringify({ name }) },
    token,
  );
}

export async function revokePlatformApiKey(keyId: string, token?: string | null): Promise<void> {
  await apiFetch<void>(`/api/v1/admin/api-keys/${keyId}`, { method: "DELETE" }, token);
}
