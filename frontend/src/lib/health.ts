import { apiFetch } from "@/lib/api-client";
import type { HealthSummary } from "@/types/health";

export async function fetchHealthSummary(): Promise<HealthSummary> {
  return apiFetch<HealthSummary>("/health/summary");
}
