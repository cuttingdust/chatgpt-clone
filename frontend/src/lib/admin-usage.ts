import { apiFetch } from "@/lib/api-client";
import type {
  UsageByModel,
  UsageDailyPoint,
  UsageRecentRow,
  UsageReport,
  UsageSummary,
} from "@/types/admin-usage";

export async function fetchUsageSummary(days = 7, token?: string | null): Promise<UsageSummary> {
  return apiFetch<UsageSummary>(`/api/v1/admin/usage/summary?days=${days}`, {}, token);
}

export async function fetchUsageByModel(days = 7, token?: string | null): Promise<UsageByModel[]> {
  return apiFetch<UsageByModel[]>(`/api/v1/admin/usage/by-model?days=${days}`, {}, token);
}

export async function fetchUsageDaily(days = 7, token?: string | null): Promise<UsageDailyPoint[]> {
  return apiFetch<UsageDailyPoint[]>(`/api/v1/admin/usage/daily?days=${days}`, {}, token);
}

export async function fetchUsageRecent(limit = 20, token?: string | null): Promise<UsageRecentRow[]> {
  return apiFetch<UsageRecentRow[]>(`/api/v1/admin/usage/recent?limit=${limit}`, {}, token);
}

export async function fetchUsageReport(days = 7, token?: string | null): Promise<UsageReport> {
  const [summary, by_model, daily, recent] = await Promise.all([
    fetchUsageSummary(days, token),
    fetchUsageByModel(days, token),
    fetchUsageDaily(days, token),
    fetchUsageRecent(20, token),
  ]);
  return { summary, by_model, daily, recent };
}

export function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return String(n);
}

export function formatUsd(n: number): string {
  if (n < 0.01) return `$${n.toFixed(4)}`;
  return `$${n.toFixed(2)}`;
}
