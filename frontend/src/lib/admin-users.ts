import { apiFetch } from "@/lib/api-client";
import type { AdminUser, AdminUserUpdatePayload } from "@/types/admin-user";
import type { UserRole } from "@/types/auth";

export interface ListAdminUsersParams {
  q?: string;
  role?: UserRole | "";
  is_active?: boolean;
}

export async function listAdminUsers(
  params: ListAdminUsersParams = {},
  token?: string | null,
): Promise<AdminUser[]> {
  const search = new URLSearchParams();
  if (params.q?.trim()) search.set("q", params.q.trim());
  if (params.role) search.set("role", params.role);
  if (params.is_active !== undefined) search.set("is_active", String(params.is_active));
  const qs = search.toString();
  return apiFetch<AdminUser[]>(`/api/v1/admin/users${qs ? `?${qs}` : ""}`, {}, token);
}

export async function updateAdminUser(
  userId: string,
  payload: AdminUserUpdatePayload,
  token?: string | null,
): Promise<AdminUser> {
  return apiFetch<AdminUser>(
    `/api/v1/admin/users/${userId}`,
    { method: "PATCH", body: JSON.stringify(payload) },
    token,
  );
}
