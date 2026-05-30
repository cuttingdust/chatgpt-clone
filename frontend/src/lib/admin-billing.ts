import type { AuditLogRow, BillingRecord, Plan, Subscription } from "@/types/admin-billing";
import { apiFetch } from "@/lib/api-client";

export async function fetchAuditLogs(token: string, action?: string): Promise<AuditLogRow[]> {
  const q = action ? `?action=${encodeURIComponent(action)}` : "";
  return apiFetch<AuditLogRow[]>(`/api/v1/admin/audit-logs${q}`, {}, token);
}

export async function fetchPlans(token: string): Promise<Plan[]> {
  return apiFetch<Plan[]>("/api/v1/admin/billing/plans", {}, token);
}

export async function fetchSubscriptions(token: string): Promise<Subscription[]> {
  return apiFetch<Subscription[]>("/api/v1/admin/billing/subscriptions", {}, token);
}

export async function fetchBillingRecords(token: string): Promise<BillingRecord[]> {
  return apiFetch<BillingRecord[]>("/api/v1/admin/billing/records", {}, token);
}

export async function assignSubscription(
  userId: string,
  planId: string,
  token: string,
): Promise<Subscription> {
  return apiFetch<Subscription>(
    "/api/v1/admin/billing/subscriptions",
    { method: "POST", body: JSON.stringify({ user_id: userId, plan_id: planId }) },
    token,
  );
}

export async function generateBillingRecord(userId: string, token: string): Promise<BillingRecord> {
  return apiFetch<BillingRecord>(
    "/api/v1/admin/billing/records/generate",
    { method: "POST", body: JSON.stringify({ user_id: userId }) },
    token,
  );
}

export const ACTION_LABELS: Record<string, string> = {
  "user.update": "更新用户",
  "api_key.create": "创建 API Key",
  "api_key.revoke": "撤销 API Key",
  "model.enable": "启用模型",
  "model.disable": "禁用模型",
  "subscription.assign": "分配套餐",
};
