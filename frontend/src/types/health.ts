export type HealthStatus = "ok" | "degraded" | "down";

export interface HealthCheck {
  status: HealthStatus;
  latency_ms?: number | null;
  detail?: string | null;
}

export interface HealthSummary {
  status: HealthStatus;
  version: string;
  env: string;
  checked_at: string;
  checks: Record<string, HealthCheck>;
}
